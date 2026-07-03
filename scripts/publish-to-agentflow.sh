#!/usr/bin/env bash
# Publish AgentFlow main to the canonical escache/agentflow repository.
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
  echo "error: cannot reach $REPO_URL" >&2
  exit 1
fi

git push -u agentflow main
git push agentflow --tags 2>/dev/null || true

echo ""
echo "Done. Canonical repo: $REPO_URL"
