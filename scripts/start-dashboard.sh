#!/usr/bin/env bash
# Start the configured live dashboard (reads agentflow.toml).
set -euo pipefail
cd "$(dirname "$0")/.."
exec python3 -m agentflow dashboard --serve
