"""Local cross-encoder / LLM reranker via FlagEmbedding. Lazy-loaded; optional dep."""
from __future__ import annotations
from functools import lru_cache

from .config import RERANK_MODEL, RERANK_FP16


@lru_cache(maxsize=1)
def _reranker():
    try:
        from FlagEmbedding import FlagLLMReranker  # type: ignore
    except ImportError as e:
        raise SystemExit(
            "Reranker requires the `rerank` extra. Install with:\n"
            "  uv tool install --reinstall --with FlagEmbedding --with torch wikiq\n"
            "or re-run install.sh with WIKIQ_INSTALL_RERANK=1."
        ) from e
    return FlagLLMReranker(RERANK_MODEL, use_fp16=RERANK_FP16)


def rerank(query: str, passages: list[str]) -> list[float]:
    if not passages:
        return []
    r = _reranker()
    pairs = [[query, p] for p in passages]
    scores = r.compute_score(pairs)
    if isinstance(scores, (int, float)):
        return [float(scores)]
    return [float(s) for s in scores]
