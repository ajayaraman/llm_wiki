"""FastMCP wrapper exposing wikiq as MCP tools."""
from __future__ import annotations

from . import config as cfg
from .chunk import chunk_markdown  # noqa: F401  (kept for parity / future use)
from .embed import embed
from .store import (
    bm25_search,
    connect,
    fetch_chunks,
    rrf_fuse,
    stats as store_stats,
    vec_search,
)


def run() -> None:
    try:
        from fastmcp import FastMCP
    except ImportError as e:
        raise SystemExit(
            "MCP requires the `mcp` extra. Install with:\n"
            "  uv tool install --reinstall --with fastmcp wikiq"
        ) from e

    mcp = FastMCP("wikiq")

    @mcp.tool()
    def search(q: str, k: int = 8, mode: str = "hybrid", rerank: bool = False) -> list[dict]:
        """Hybrid search over the wiki. mode: hybrid | bm25 | vec."""
        v = cfg.vault()
        conn = connect(v)
        if mode == "bm25":
            cand = bm25_search(conn, q, 50)
        elif mode == "vec":
            qvec = embed([q])[0]
            cand = vec_search(conn, qvec, 50)
        else:
            qvec = embed([q])[0]
            cand = rrf_fuse(bm25_search(conn, q, 50), vec_search(conn, qvec, 50))[:50]
        rows = fetch_chunks(conn, [cid for cid, _ in cand])
        if rerank and rows:
            from .rerank import rerank as do_rerank
            scores = do_rerank(q, [r["text"] for r in rows])
            rows = [r for _, r in sorted(zip(scores, rows), key=lambda x: -x[0])]
        return rows[:k]

    @mcp.tool()
    def fetch(path: str) -> str:
        """Fetch the full text of a wiki document by vault-relative path."""
        p = cfg.vault() / path
        return p.read_text(encoding="utf-8", errors="replace")

    @mcp.tool()
    def stats() -> dict:
        """Index size + configured models."""
        conn = connect(cfg.vault())
        s = store_stats(conn)
        s.update(
            {
                "embed_model": cfg.EMBED_MODEL,
                "embed_base": cfg.EMBED_BASE,
                "rerank_model": cfg.RERANK_MODEL,
                "rerank_enabled": cfg.RERANK_ENABLED,
            }
        )
        return s

    mcp.run()
