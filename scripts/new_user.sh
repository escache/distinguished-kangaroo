#!/usr/bin/env bash
# First-run script for new users — thin wrapper around `agentflow welcome`
set -euo pipefail
cd "$(dirname "$0")/.."
pip install -e ".[dev]" -q
python3 -m agentflow welcome "$@"
