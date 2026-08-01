#!/usr/bin/env bash
# Remote worker bootstrap — run ON the pod via SSH.
# Args: START END WORKER_ID
set -euo pipefail
START="${1:?start config index}"
END="${2:?end config index}"
WORKER_ID="${3:-0}"
REPO="${REPO:-/workspace/dk}"
LOG="/workspace/p135/worker-${WORKER_ID}.log"
mkdir -p /workspace/p135

exec > >(tee -a "$LOG") 2>&1
echo "=== worker $WORKER_ID configs $START-$END $(date -Iseconds) ==="

export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq git build-essential cmake python3-pip python3-venv

if [[ ! -d "$REPO/kangaroo_solver" ]]; then
  echo "ERROR: $REPO missing — orchestrator must upload repo tarball first" >&2
  exit 1
fi
cd "$REPO"

if [[ ! -d .venv ]]; then
  python3 -m venv .venv
  .venv/bin/pip install -q --upgrade pip
  .venv/bin/pip install -q -r vultr/requirements-gpu.txt coincurve
fi

if [[ ! -x "$REPO/bin/rckangaroo" ]]; then
  bash scripts/setup_rckangaroo_local.sh
fi

export PATH="$REPO/bin:${PATH:-}"
export SOLVER=rckangaroo
export CONFIG_DIR="$REPO/output/ctheory_gpu_d1"
export SOLVED="$REPO/output/SOLVED.txt"

nvidia-smi --query-gpu=name,utilization.gpu --format=csv,noheader
bash vultr/run_gpu_d1_batch.sh "$START" "$END" 0
echo "=== worker $WORKER_ID finished $(date -Iseconds) ==="
