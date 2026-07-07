#!/usr/bin/env bash
# Push AgentFlow to its own GitHub repository (full main history + tags).
set -euo pipefail

REPO_URL="${1:-https://github.com/escache/agentflow.git}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if ! git rev-parse --verify main >/dev/null 2>&1; then
  echo "error: main branch not found" >&2
  exit 1
fi

echo "Publishing main -> $REPO_URL"
git remote remove agentflow 2>/dev/null || true
git remote add agentflow "$REPO_URL"

if ! git ls-remote --exit-code agentflow >/dev/null 2>&1; then
  echo "error: cannot reach $REPO_URL — create an empty repo first:" >&2
  echo "  https://github.com/organizations/escache/repositories/new" >&2
  echo "  Name: agentflow | Private | Do NOT add README/license/gitignore" >&2
  exit 1
fi

git push -u agentflow main
git push agentflow --tags 2>/dev/null || true

echo ""
echo "Done. Canonical repo:"
echo "  $REPO_URL"
echo "  https://github.com/escache/agentflow/tree/main"
