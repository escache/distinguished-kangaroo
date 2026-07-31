#!/usr/bin/env bash
# Bootstrap vanity-btc on a RunPod GPU worker.
# Called via SSH after deploy_vanity_btc.sh copies the repo tarball.
set -euo pipefail

REPO="${REPO:-/workspace/dk}"
PREFIX="${VANITY_PREFIX:-1Test}"
BLOCKS="${VANITY_BLOCKS:-2048}"
ITERS="${VANITY_ITERS:-1024}"
POD_ID="${POD_ID:-0}"
POD_COUNT="${POD_COUNT:-1}"
LOG="/workspace/vanity/run.log"

mkdir -p /workspace/vanity
cd "$REPO"

echo "=== vanity-btc bootstrap $(date -Iseconds) ===" | tee "$LOG"
export PATH="/usr/local/cuda/bin:/usr/local/cuda-12.8/bin:/usr/local/cuda-12/bin:${PATH:-}"
nvidia-smi | tee -a "$LOG" || { echo "FATAL: no GPU" | tee -a "$LOG"; exit 1; }

if ! command -v nvcc &>/dev/null; then
  echo "Installing CUDA toolkit..." | tee -a "$LOG"
  apt-get update -qq
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq cuda-nvcc-12-8 2>/dev/null \
    || DEBIAN_FRONTEND=noninteractive apt-get install -y -qq nvidia-cuda-toolkit 2>/dev/null \
    || true
fi

arch=""
if command -v nvidia-smi &>/dev/null; then
  cap=$(nvidia-smi --query-gpu=compute_cap --format=csv,noheader 2>/dev/null | head -1 | tr -d '.')
  case "$cap" in
    120) arch=sm_120 ;;
    100) arch=sm_100 ;;
    90)  arch=sm_90 ;;
    89)  arch=sm_89 ;;
    86)  arch=sm_86 ;;
    80)  arch=sm_80 ;;
    75)  arch=sm_75 ;;
    *)   arch=sm_86 ;;
  esac
fi
echo "CUDA arch: ${arch:-sm_86}" | tee -a "$LOG"

make -C cuda/vanity vanity-btc CUDA_ARCH="${arch:-sm_86}" 2>&1 | tee -a "$LOG"
make -C cuda/vanity self-test-host-btc 2>&1 | tee -a "$LOG"

BIN="$REPO/cuda/vanity/vanity-btc"
echo "Starting: $BIN --prefix $PREFIX --devices all --blocks $BLOCKS --iters $ITERS" | tee -a "$LOG"

exec "$BIN" \
  --prefix "$PREFIX" \
  --devices all \
  --blocks "$BLOCKS" \
  --iters "$ITERS" \
  2>&1 | tee -a "$LOG"
