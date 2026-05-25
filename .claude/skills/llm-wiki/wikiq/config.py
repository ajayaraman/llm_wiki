import os
from pathlib import Path


def vault() -> Path:
    v = os.getenv("WIKIQ_VAULT")
    if not v:
        raise SystemExit(
            "WIKIQ_VAULT is not set. Set it to your vault root, e.g.\n"
            "  export WIKIQ_VAULT=~/Desktop/arvind/llmwiki\n"
            "or pass --vault to the command."
        )
    return Path(v).expanduser().resolve()


def db_path(vault_dir: Path | None = None) -> Path:
    v = vault_dir or vault()
    return v / ".wikiq" / "index.sqlite"


# Embedder (OpenAI-compatible endpoint, e.g. LM Studio)
EMBED_BASE = os.getenv("WIKIQ_EMBED_BASE", "http://localhost:1234/v1")
EMBED_MODEL = os.getenv("WIKIQ_EMBED_MODEL", "text-embedding-embeddinggemma-300m")
EMBED_KEY = os.getenv("WIKIQ_EMBED_KEY", "lm-studio")
EMBED_DIM = int(os.getenv("WIKIQ_EMBED_DIM", "768"))

# Reranker (in-process via FlagEmbedding, optional)
RERANK_ENABLED = os.getenv("WIKIQ_RERANK", "0") == "1"
RERANK_MODEL = os.getenv("WIKIQ_RERANK_MODEL", "BAAI/bge-reranker-v2-gemma")
RERANK_FP16 = os.getenv("WIKIQ_RERANK_FP16", "1") == "1"

# Indexing
CHUNK_TARGET_CHARS = int(os.getenv("WIKIQ_CHUNK_CHARS", "2000"))   # ~500 tokens
CHUNK_OVERLAP_CHARS = int(os.getenv("WIKIQ_CHUNK_OVERLAP", "200"))

# Roots to index inside the vault, relative paths, colon-separated.
# Default skips raw/assets (binaries) and the .wikiq cache dir.
INDEX_ROOTS = os.getenv("WIKIQ_ROOTS", "wiki:concepts:raw").split(":")
EXCLUDE_DIRS = set(os.getenv("WIKIQ_EXCLUDE", ".obsidian:.wikiq:.git:raw/assets").split(":"))
