"""SQLite + FTS5 + sqlite-vec storage and hybrid search."""
from __future__ import annotations
import hashlib
import sqlite3
import struct
from pathlib import Path
from typing import Iterable

import sqlite_vec

from .config import EMBED_DIM, EXCLUDE_DIRS, INDEX_ROOTS, db_path


def _pack_vec(vec: list[float]) -> bytes:
    return struct.pack(f"{len(vec)}f", *vec)


def connect(vault: Path) -> sqlite3.Connection:
    p = db_path(vault)
    p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(p)
    conn.enable_load_extension(True)
    sqlite_vec.load(conn)
    conn.enable_load_extension(False)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        f"""
        CREATE TABLE IF NOT EXISTS docs(
          id INTEGER PRIMARY KEY,
          path TEXT UNIQUE NOT NULL,
          mtime REAL NOT NULL,
          sha TEXT NOT NULL,
          title TEXT
        );

        CREATE TABLE IF NOT EXISTS chunks(
          id INTEGER PRIMARY KEY,
          doc_id INTEGER NOT NULL REFERENCES docs(id) ON DELETE CASCADE,
          ord INTEGER NOT NULL,
          text TEXT NOT NULL,
          heading TEXT
        );
        CREATE INDEX IF NOT EXISTS chunks_by_doc ON chunks(doc_id);

        CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
          text, heading,
          content='chunks', content_rowid='id',
          tokenize='porter unicode61'
        );

        CREATE TRIGGER IF NOT EXISTS chunks_ai AFTER INSERT ON chunks BEGIN
          INSERT INTO chunks_fts(rowid, text, heading) VALUES (new.id, new.text, new.heading);
        END;
        CREATE TRIGGER IF NOT EXISTS chunks_ad AFTER DELETE ON chunks BEGIN
          INSERT INTO chunks_fts(chunks_fts, rowid, text, heading) VALUES ('delete', old.id, old.text, old.heading);
        END;
        CREATE TRIGGER IF NOT EXISTS chunks_au AFTER UPDATE ON chunks BEGIN
          INSERT INTO chunks_fts(chunks_fts, rowid, text, heading) VALUES ('delete', old.id, old.text, old.heading);
          INSERT INTO chunks_fts(rowid, text, heading) VALUES (new.id, new.text, new.heading);
        END;
        """
    )
    # vec0 must be created separately because the CREATE VIRTUAL TABLE statement
    # is dimension-specific and we want it to track EMBED_DIM.
    conn.execute(
        f"CREATE VIRTUAL TABLE IF NOT EXISTS chunks_vec USING vec0(embedding float[{EMBED_DIM}])"
    )
    conn.commit()


def walk_vault(vault: Path) -> Iterable[Path]:
    for root in INDEX_ROOTS:
        base = vault / root
        if not base.exists():
            continue
        for p in base.rglob("*.md"):
            rel = p.relative_to(vault)
            # Skip any path that contains an excluded segment.
            parts = set(str(rel).split("/"))
            if parts & EXCLUDE_DIRS:
                continue
            yield p


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="replace")).hexdigest()


def upsert_doc(
    conn: sqlite3.Connection,
    rel_path: str,
    mtime: float,
    sha: str,
    title: str | None,
) -> int:
    cur = conn.execute(
        """
        INSERT INTO docs(path, mtime, sha, title) VALUES(?, ?, ?, ?)
        ON CONFLICT(path) DO UPDATE SET mtime=excluded.mtime, sha=excluded.sha, title=excluded.title
        RETURNING id
        """,
        (rel_path, mtime, sha, title),
    )
    return cur.fetchone()[0]


def delete_doc_chunks(conn: sqlite3.Connection, doc_id: int) -> None:
    # First drop vec rows for this doc's chunks
    chunk_ids = [r[0] for r in conn.execute("SELECT id FROM chunks WHERE doc_id=?", (doc_id,))]
    if chunk_ids:
        qmarks = ",".join("?" * len(chunk_ids))
        conn.execute(f"DELETE FROM chunks_vec WHERE rowid IN ({qmarks})", chunk_ids)
    conn.execute("DELETE FROM chunks WHERE doc_id=?", (doc_id,))


def insert_chunks(
    conn: sqlite3.Connection,
    doc_id: int,
    chunks: list[tuple[int, str, str]],
    embeddings: list[list[float]],
) -> None:
    assert len(chunks) == len(embeddings)
    for (ord_, text, heading), vec in zip(chunks, embeddings):
        cur = conn.execute(
            "INSERT INTO chunks(doc_id, ord, text, heading) VALUES(?, ?, ?, ?)",
            (doc_id, ord_, text, heading),
        )
        cid = cur.lastrowid
        conn.execute(
            "INSERT INTO chunks_vec(rowid, embedding) VALUES(?, ?)",
            (cid, _pack_vec(vec)),
        )


def existing_docs(conn: sqlite3.Connection) -> dict[str, tuple[int, float, str]]:
    """Return {rel_path: (id, mtime, sha)} for existing docs."""
    return {
        r[0]: (r[1], r[2], r[3])
        for r in conn.execute("SELECT path, id, mtime, sha FROM docs")
    }


def delete_doc(conn: sqlite3.Connection, doc_id: int) -> None:
    delete_doc_chunks(conn, doc_id)
    conn.execute("DELETE FROM docs WHERE id=?", (doc_id,))


def stats(conn: sqlite3.Connection) -> dict:
    d = conn.execute("SELECT COUNT(*) FROM docs").fetchone()[0]
    c = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
    v = conn.execute("SELECT COUNT(*) FROM chunks_vec").fetchone()[0]
    return {"docs": d, "chunks": c, "vectors": v}


# ---------- search ----------

def _fts_escape(q: str) -> str:
    """Quote the query for FTS5 MATCH so punctuation is treated as literal."""
    # Wrap each whitespace-separated token in double quotes; escape internal quotes.
    toks = [t.replace('"', '""') for t in q.split() if t]
    if not toks:
        return '""'
    return " ".join(f'"{t}"' for t in toks)


def bm25_search(conn: sqlite3.Connection, q: str, limit: int) -> list[tuple[int, float]]:
    rows = conn.execute(
        """
        SELECT rowid, bm25(chunks_fts) AS score
        FROM chunks_fts WHERE chunks_fts MATCH ?
        ORDER BY score LIMIT ?
        """,
        (_fts_escape(q), limit),
    ).fetchall()
    return [(r[0], r[1]) for r in rows]


def vec_search(conn: sqlite3.Connection, qvec: list[float], limit: int) -> list[tuple[int, float]]:
    rows = conn.execute(
        """
        SELECT rowid, distance
        FROM chunks_vec
        WHERE embedding MATCH ? AND k = ?
        ORDER BY distance
        """,
        (_pack_vec(qvec), limit),
    ).fetchall()
    return [(r[0], r[1]) for r in rows]


def rrf_fuse(
    bm25: list[tuple[int, float]],
    vec: list[tuple[int, float]],
    k: int = 60,
) -> list[tuple[int, float]]:
    scores: dict[int, float] = {}
    for rank, (cid, _) in enumerate(bm25, start=1):
        scores[cid] = scores.get(cid, 0.0) + 1.0 / (k + rank)
    for rank, (cid, _) in enumerate(vec, start=1):
        scores[cid] = scores.get(cid, 0.0) + 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda x: -x[1])


def fetch_chunks(conn: sqlite3.Connection, chunk_ids: list[int]) -> list[dict]:
    if not chunk_ids:
        return []
    qmarks = ",".join("?" * len(chunk_ids))
    order = {cid: i for i, cid in enumerate(chunk_ids)}
    rows = conn.execute(
        f"""
        SELECT c.id, c.text, c.heading, c.ord, d.path, d.title
        FROM chunks c JOIN docs d ON d.id = c.doc_id
        WHERE c.id IN ({qmarks})
        """,
        chunk_ids,
    ).fetchall()
    out = [
        {
            "chunk_id": r[0],
            "text": r[1],
            "heading": r[2],
            "ord": r[3],
            "path": r[4],
            "title": r[5],
        }
        for r in rows
    ]
    out.sort(key=lambda x: order[x["chunk_id"]])
    return out
