# llm-wiki skill + `wikiq` retrieval CLI

This skill teaches Claude to maintain a personal Obsidian-style markdown wiki and ships `wikiq`, a local hybrid-RAG CLI (SQLite + FTS5 + sqlite-vec) used by the skill for retrieval.

## Install

Requires Python ≥ 3.11 and `uv`.

```bash
cd ~/.claude/skills/llm-wiki
./install.sh                          # base (lightweight)
WIKIQ_INSTALL_RERANK=1 ./install.sh   # + local reranker (torch, ~2 GB)
```

This puts `wikiq` on your `$PATH` via `uv tool install --editable`.

## Configure (local LM Studio)

1. In LM Studio, load an embedding model (default: `embeddinggemma-300m`, 768-dim) and start the local server on `http://localhost:1234`.
2. Export vault + (optionally) override defaults:

   ```bash
   export WIKIQ_VAULT=~/Desktop/arvind/llmwiki
   export WIKIQ_EMBED_BASE=http://localhost:1234/v1
   export WIKIQ_EMBED_MODEL=text-embedding-embeddinggemma-300m
   export WIKIQ_EMBED_DIM=768
   # optional reranker (needs the rerank extra installed)
   export WIKIQ_RERANK=1
   export WIKIQ_RERANK_MODEL=BAAI/bge-reranker-v2-gemma
   ```

3. Initialize and index:

   ```bash
   wikiq init
   wikiq index            # full first pass
   wikiq stats
   wikiq query "what do I know about EmbeddingGemma" --k 5
   ```

## Commands

| Command | Purpose |
| --- | --- |
| `wikiq init` | Create `<vault>/.wikiq/index.sqlite` and schema |
| `wikiq index [--full]` | Walk vault, embed changed files (sha+mtime tracked) |
| `wikiq update` | Alias for incremental index |
| `wikiq query Q [--k N] [--mode hybrid|bm25|vec] [--rerank/--no-rerank] [--json]` | Search |
| `wikiq get <path|#chunk_id>` | Print a document or chunk |
| `wikiq stats` | Index counts + configured models |
| `wikiq mcp` | Run as an MCP server (stdio) for Claude Code |

## MCP integration

```bash
claude mcp add wikiq -- wikiq mcp --vault "$WIKIQ_VAULT"
```

Then the skill calls `mcp__wikiq__search`, `mcp__wikiq__fetch`, `mcp__wikiq__stats`.

## Environment variables

| Var | Default | Notes |
| --- | --- | --- |
| `WIKIQ_VAULT` | (required) | Vault root |
| `WIKIQ_EMBED_BASE` | `http://localhost:1234/v1` | OpenAI-compatible base URL |
| `WIKIQ_EMBED_MODEL` | `text-embedding-embeddinggemma-300m` | Embedder name as exposed by the server |
| `WIKIQ_EMBED_KEY` | `lm-studio` | API key (LM Studio ignores it) |
| `WIKIQ_EMBED_DIM` | `768` | Must match the model's output dimension |
| `WIKIQ_RERANK` | `0` | `1` to rerank by default |
| `WIKIQ_RERANK_MODEL` | `BAAI/bge-reranker-v2-gemma` | Loaded in-process via FlagEmbedding |
| `WIKIQ_RERANK_FP16` | `1` | fp16 to fit in memory |
| `WIKIQ_ROOTS` | `wiki:concepts:raw` | Subdirs to index, colon-separated |
| `WIKIQ_EXCLUDE` | `.obsidian:.wikiq:.git:raw/assets` | Path segments to skip |
| `WIKIQ_CHUNK_CHARS` | `2000` | Target chunk size in chars (~500 tokens) |
| `WIKIQ_CHUNK_OVERLAP` | `200` | Overlap between chunks |

## Notes

- The index lives at `<vault>/.wikiq/index.sqlite`. Add `.wikiq/` to your Obsidian "Excluded files" and to `.gitignore`.
- Reranking with `bge-reranker-v2-gemma` is heavy in CLI mode (model loads each invocation). Use the MCP server mode for amortized loads, or set `WIKIQ_RERANK_MODEL=BAAI/bge-reranker-v2-m3` for a smaller, faster option.
- The schema is dimension-fixed at index creation. Changing `WIKIQ_EMBED_DIM` later requires `rm -rf <vault>/.wikiq && wikiq init && wikiq index --full`.
