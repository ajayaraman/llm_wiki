#!/usr/bin/env bash
# Install wikiq from this skill directory using uv.
# Usage:
#   ./install.sh                         # base install
#   WIKIQ_INSTALL_RERANK=1 ./install.sh  # include FlagEmbedding + torch
#   WIKIQ_INSTALL_MCP=1 ./install.sh     # include fastmcp
set -euo pipefail

cd "$(dirname "$0")"
SKILL_DIR="$(pwd)"
echo "installing wikiq from $SKILL_DIR"

EXTRAS=""
[[ "${WIKIQ_INSTALL_RERANK:-0}" == "1" ]] && EXTRAS="${EXTRAS}rerank,"
[[ "${WIKIQ_INSTALL_MCP:-1}" == "1" ]] && EXTRAS="${EXTRAS}mcp,"
EXTRAS="${EXTRAS%,}"

if [[ -n "$EXTRAS" ]]; then
  uv tool install --force --editable ".[${EXTRAS}]"
else
  uv tool install --force --editable "."
fi

echo
echo "verify with:  wikiq --help"
echo
if command -v claude >/dev/null 2>&1; then
  echo "register MCP server (optional):"
  echo "  claude mcp add wikiq -- wikiq mcp --vault \"\$WIKIQ_VAULT\""
fi
