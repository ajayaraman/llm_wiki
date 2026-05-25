"""OpenAI-compatible embedding client. Works with LM Studio, Ollama (via /v1), llama-server, etc."""
from __future__ import annotations
from functools import lru_cache

from openai import OpenAI

from .config import EMBED_BASE, EMBED_KEY, EMBED_MODEL, EMBED_DIM


@lru_cache(maxsize=1)
def _client() -> OpenAI:
    return OpenAI(base_url=EMBED_BASE, api_key=EMBED_KEY)


def embed(texts: list[str], batch: int = 64) -> list[list[float]]:
    if not texts:
        return []
    out: list[list[float]] = []
    c = _client()
    for i in range(0, len(texts), batch):
        chunk = texts[i : i + batch]
        r = c.embeddings.create(model=EMBED_MODEL, input=chunk)
        for d in r.data:
            v = d.embedding
            if len(v) != EMBED_DIM:
                raise SystemExit(
                    f"Embedding dimension mismatch: got {len(v)}, expected {EMBED_DIM}. "
                    f"Set WIKIQ_EMBED_DIM to {len(v)} and re-init the index, "
                    f"or load a model that produces {EMBED_DIM}-dim vectors."
                )
            out.append(v)
    return out
