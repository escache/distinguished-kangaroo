#!/usr/bin/env bash
# Remote worker bootstrap — run ON the pod via SSH.
# Args: START COUNT WORKER_ID WORD_ORDER [OFFSET_WINDOW]
set -euo pipefail
START="${1:?seed start}"
COUNT="${2:?seed count}"
WORKER_ID="${3:-0}"
WORD_ORDER="${4:-both}"
OFFSET_WINDOW="${5:-65535}"
REPO="${REPO:-/workspace/dk}"
TARGET_ADDR="${TARGET_ADDR:-1Prestige1zSYorBdz94KA2UbJW3hYLTn4}"
WORKDIR="/workspace/profanity"
LOG="$WORKDIR/worker-${WORKER_ID}.log"

mkdir -p "$WORKDIR"
exec > >(tee -a "$LOG") 2>&1
echo "=== profanity worker $WORKER_ID seeds $START +$COUNT order=$WORD_ORDER offset_window=$OFFSET_WINDOW $(date -Iseconds) ==="

export DEBIAN_FRONTEND=noninteractive
export PATH="/usr/local/cuda/bin:${PATH:-}"
apt-get update -qq
apt-get install -y -qq build-essential python3 curl

if [[ ! -d "$REPO/rust/profanity_scan/cuda" ]]; then
  echo "ERROR: $REPO missing profanity CUDA sources" >&2
  exit 1
fi

detect_gpu_arch() {
  if [[ -n "${GPU_ARCH:-}" ]]; then
    echo "$GPU_ARCH"
    return
  fi
  local name
  name=$(nvidia-smi --query-gpu=name --format=csv,noheader | head -1)
  case "$name" in
    *5090*|*5080*) echo "sm_120" ;;
    *4090*|*4080*|*L40*) echo "sm_89" ;;
    *3090*|*A100*) echo "sm_80" ;;
    *) echo "sm_89" ;;
  esac
}

ARCH=$(detect_gpu_arch)
BIN="$WORKDIR/profanity_cuda"
SRC="$REPO/rust/profanity_scan/cuda/profanity_cuda.cu"
CUH="$REPO/rust/profanity_scan/cuda/secp256k1_cuda.cuh"
if [[ ! -x "$BIN" || "$SRC" -nt "$BIN" || "$CUH" -nt "$BIN" ]]; then
  echo "Building profanity_cuda for $ARCH..."
  nvcc -O3 -arch="$ARCH" -o "$BIN" "$SRC"
fi

INDEX="$WORKDIR/prestige.h160"
if [[ ! -f "$INDEX" ]]; then
  python3 "$REPO/scripts/build_target_index.py" "$TARGET_ADDR" -o "$INDEX"
fi

nvidia-smi --query-gpu=name,utilization.gpu,memory.used --format=csv,noheader

run_order() {
  local order=$1
  local out="$WORKDIR/hits-${WORKER_ID}-${order}.jsonl"
  local cp="$WORKDIR/checkpoint-${WORKER_ID}-${order}.txt"
  local run_start=$START
  local run_count=$COUNT
  if [[ -f "$cp" ]]; then
    run_start=$(cat "$cp")
    run_count=$((START + COUNT - run_start))
    echo "Resuming $order from seed $run_start"
  fi
  echo "CMD: $BIN --index $INDEX --target-address $TARGET_ADDR --verbose --block 4096 --closest-out $WORKDIR/closest-${WORKER_ID}-${order}.jsonl --start $run_start --count $run_count --word-order $order --offset-window $OFFSET_WINDOW --out $out"
  "$BIN" --index "$INDEX" --target-address "$TARGET_ADDR" --verbose --block 4096 \
    --closest-out "$WORKDIR/closest-${WORKER_ID}-${order}.jsonl" \
    --start "$run_start" --count "$run_count" --word-order "$order" \
    --offset-window "$OFFSET_WINDOW" --out "$out"
  echo "$((START + COUNT - 1))" > "$cp"
}

case "$WORD_ORDER" in
  both)
    run_order high
    run_order low
    ;;
  *)
    run_order "$WORD_ORDER"
    ;;
esac
echo "=== worker $WORKER_ID finished $(date -Iseconds) ==="
