#!/usr/bin/env bash
# Publish AgentFlow main to the canonical escache/agentflow repository.
#
# Usage (any one of these):
#   bash scripts/publish-to-agentflow.sh
#   GITHUB_TOKEN=ghp_xxx bash scripts/publish-to-agentflow.sh
#   bash scripts/publish-to-agentflow.sh https://github.com/escache/agentflow.git
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

TARGET="${1:-https://github.com/escache/agentflow.git}"
TOKEN="${GITHUB_TOKEN:-${AGENTFLOW_SYNC_TOKEN:-}}"

if [ -z "$TOKEN" ] && command -v gh >/dev/null 2>&1; then
  TOKEN="$(gh auth token 2>/dev/null || true)"
fi

if [ -n "$TOKEN" ]; then
  REPO_URL="https://x-access-token:${TOKEN}@github.com/escache/agentflow.git"
else
  REPO_URL="$TARGET"
fi

if ! git rev-parse --verify main >/dev/null 2>&1; then
  echo "error: main branch not found" >&2
  exit 1
fi

echo "Publishing main ($(git rev-parse --short main)) -> escache/agentflow"
git remote remove agentflow 2>/dev/null || true
git remote add agentflow "$REPO_URL"

if ! git ls-remote --exit-code agentflow >/dev/null 2>&1; then
  echo "error: cannot reach agentflow (check token / network)" >&2
  exit 1
fi

git push -u agentflow main --force
git push agentflow --tags 2>/dev/null || true

echo ""
echo "Done: https://github.com/escache/agentflow @ $(git rev-parse --short main)"
