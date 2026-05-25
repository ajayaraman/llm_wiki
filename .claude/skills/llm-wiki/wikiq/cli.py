"""Typer CLI surface for wikiq."""
from __future__ import annotations
import json
import os
import time
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from . import config as cfg
from .chunk import chunk_markdown
from .embed import embed
from .store import (
    bm25_search,
    connect,
    delete_doc,
    existing_docs,
    fetch_chunks,
    init_schema,
    insert_chunks,
    rrf_fuse,
    sha256_text,
    stats as store_stats,
    upsert_doc,
    vec_search,
    walk_vault,
)

app = typer.Typer(
    no_args_is_help=True,
    add_completion=False,
    help="Local hybrid-RAG over a markdown wiki (FTS5 + sqlite-vec).",
)
console = Console()


def _resolve_vault(vault: Path | None) -> Path:
    if vault:
        return vault.expanduser().resolve()
    return cfg.vault()


@app.command()
def init(vault: Path = typer.Option(None, "--vault", "-v", help="Vault root.")):
    """Create the index database and schema."""
    v = _resolve_vault(vault)
    conn = connect(v)
    init_schema(conn)
    console.print(f"[green]initialized[/green] {cfg.db_path(v)} (embed dim={cfg.EMBED_DIM})")


@app.command()
def index(
    vault: Path = typer.Option(None, "--vault", "-v"),
    full: bool = typer.Option(False, "--full", help="Re-embed every doc, even unchanged."),
):
    """Walk the vault and (re)embed changed markdown files."""
    v = _resolve_vault(vault)
    conn = connect(v)
    init_schema(conn)

    existing = existing_docs(conn)
    seen: set[str] = set()
    n_new = n_upd = n_skip = 0
    t0 = time.time()

    files = list(walk_vault(v))
    console.print(f"scanning {len(files)} files under {v} ...")

    for p in files:
        rel = str(p.relative_to(v))
        seen.add(rel)
        text = p.read_text(encoding="utf-8", errors="replace")
        sha = sha256_text(text)
        mtime = p.stat().st_mtime

        prev = existing.get(rel)
        if prev and not full and prev[2] == sha:
            n_skip += 1
            continue

        title, chunks = chunk_markdown(text)
        if not chunks:
            # Empty doc — drop if it existed before.
            if prev:
                delete_doc(conn, prev[0])
            continue

        if prev:
            # Replace chunks for this doc.
            delete_doc(conn, prev[0])

        doc_id = upsert_doc(conn, rel, mtime, sha, title)
        texts = [c.text for c in chunks]
        vecs = embed(texts)
        triples = [(c.ord, c.text, c.heading) for c in chunks]
        insert_chunks(conn, doc_id, triples, vecs)
        conn.commit()

        if prev:
            n_upd += 1
            console.print(f"  [yellow]update[/yellow] {rel} ({len(chunks)} chunks)")
        else:
            n_new += 1
            console.print(f"  [green]new   [/green] {rel} ({len(chunks)} chunks)")

    # Purge docs that no longer exist on disk.
    n_del = 0
    for rel, (doc_id, _, _) in existing.items():
        if rel not in seen:
            delete_doc(conn, doc_id)
            n_del += 1
            console.print(f"  [red]delete[/red] {rel}")
    conn.commit()

    dt = time.time() - t0
    console.print(
        f"[bold]done[/bold] new={n_new} updated={n_upd} skipped={n_skip} "
        f"deleted={n_del} in {dt:.1f}s"
    )


@app.command()
def update(vault: Path = typer.Option(None, "--vault", "-v")):
    """Alias for `index` (incremental)."""
    index(vault=vault, full=False)


@app.command()
def query(
    q: str = typer.Argument(..., help="Query string."),
    k: int = typer.Option(8, "--k", help="Final results to return."),
    pool: int = typer.Option(50, "--pool", help="Candidate pool size before rerank/fusion."),
    mode: str = typer.Option("hybrid", "--mode", help="hybrid | bm25 | vec"),
    rerank: bool = typer.Option(
        cfg.RERANK_ENABLED,
        "--rerank/--no-rerank",
        help="Apply local cross-encoder rerank to the candidate pool.",
    ),
    vault: Path = typer.Option(None, "--vault", "-v"),
    as_json: bool = typer.Option(False, "--json", help="Emit JSON instead of a table."),
):
    """Search the wiki."""
    v = _resolve_vault(vault)
    conn = connect(v)

    if mode == "bm25":
        candidates = bm25_search(conn, q, pool)
    elif mode == "vec":
        qvec = embed([q])[0]
        candidates = vec_search(conn, qvec, pool)
    else:
        qvec = embed([q])[0]
        bm = bm25_search(conn, q, pool)
        vc = vec_search(conn, qvec, pool)
        candidates = rrf_fuse(bm, vc)[:pool]

    chunk_ids = [cid for cid, _ in candidates]
    rows = fetch_chunks(conn, chunk_ids)

    if rerank and rows:
        from .rerank import rerank as do_rerank  # lazy import
        scores = do_rerank(q, [r["text"] for r in rows])
        rows = [r for _, r in sorted(zip(scores, rows), key=lambda x: -x[0])]

    rows = rows[:k]

    if as_json:
        typer.echo(json.dumps(rows, ensure_ascii=False, indent=2))
        return

    table = Table(show_lines=True)
    table.add_column("#", style="dim", width=3)
    table.add_column("path", style="cyan")
    table.add_column("heading", style="magenta")
    table.add_column("excerpt")
    for i, r in enumerate(rows, 1):
        snippet = r["text"].strip().replace("\n", " ")
        if len(snippet) > 220:
            snippet = snippet[:217] + "..."
        table.add_row(str(i), r["path"], r["heading"] or "", snippet)
    console.print(table)


@app.command()
def get(
    target: str = typer.Argument(..., help="Path (relative to vault) or '#<chunk_id>'."),
    vault: Path = typer.Option(None, "--vault", "-v"),
):
    """Print a document or a specific chunk."""
    v = _resolve_vault(vault)
    if target.startswith("#"):
        conn = connect(v)
        rows = fetch_chunks(conn, [int(target[1:])])
        if not rows:
            raise typer.Exit(1)
        r = rows[0]
        console.print(f"[bold cyan]{r['path']}[/bold cyan]  [magenta]{r['heading']}[/magenta]")
        console.print(r["text"])
        return
    p = (v / target).resolve()
    if not p.exists():
        console.print(f"[red]not found:[/red] {p}")
        raise typer.Exit(1)
    console.print(p.read_text(encoding="utf-8", errors="replace"))


@app.command()
def stats(vault: Path = typer.Option(None, "--vault", "-v")):
    """Show index counts."""
    v = _resolve_vault(vault)
    conn = connect(v)
    s = store_stats(conn)
    console.print(f"vault:   {v}")
    console.print(f"db:      {cfg.db_path(v)}")
    console.print(f"docs:    {s['docs']}")
    console.print(f"chunks:  {s['chunks']}")
    console.print(f"vectors: {s['vectors']}")
    console.print(f"embed:   {cfg.EMBED_MODEL} @ {cfg.EMBED_BASE} (dim={cfg.EMBED_DIM})")
    console.print(f"rerank:  {cfg.RERANK_MODEL} (enabled={cfg.RERANK_ENABLED})")


@app.command()
def mcp(vault: Path = typer.Option(None, "--vault", "-v")):
    """Run as an MCP server (stdio)."""
    if vault:
        os.environ["WIKIQ_VAULT"] = str(vault.expanduser().resolve())
    from .mcp_server import run
    run()
