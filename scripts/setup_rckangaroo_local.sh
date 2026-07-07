#!/usr/bin/env bash
# Build RCKangaroo for local GPU hunt (repo-relative paths).
set -euo pipefail

REPO="${REPO:-$(cd "$(dirname "$0")/.." && pwd)}"
RC_DIR="${RC_DIR:-$REPO/vendor/RCKangaroo}"
LOG="${LOG:-$REPO/output/rckangaroo_build.log}"

mkdir -p "$(dirname "$LOG")"
exec > >(tee -a "$LOG") 2>&1
echo "=== Local RCKangaroo setup $(date -Iseconds) ==="
echo "REPO=$REPO"
echo "RC_DIR=$RC_DIR"

if ! command -v nvidia-smi &>/dev/null; then
  echo "WARNING: nvidia-smi not found — install NVIDIA drivers + CUDA toolkit first."
  echo "  Ubuntu: https://developer.nvidia.com/cuda-downloads"
else
  nvidia-smi || true
fi

if [[ ! -d "$RC_DIR" ]]; then
  git clone --depth 1 https://github.com/RetiredC/RCKangaroo.git "$RC_DIR"
fi

cd "$RC_DIR"

if [[ -d /usr/local/cuda ]]; then
  export CUDA_PATH=/usr/local/cuda
elif compgen -G "/usr/local/cuda-*" >/dev/null; then
  export CUDA_PATH=$(ls -d /usr/local/cuda-* 2>/dev/null | tail -1)
fi
export PATH="${CUDA_PATH:-/usr/local/cuda}/bin:$PATH"

make clean 2>/dev/null || true
make -j"$(nproc)" CUDA_PATH="${CUDA_PATH:-/usr/local/cuda}"

BIN=""
for candidate in ./rckangaroo ./RCKangaroo ./bin/rckangaroo; do
  if [[ -x "$candidate" ]]; then
    BIN="$candidate"
    break
  fi
done

if [[ -z "$BIN" ]]; then
  echo "ERROR: rckangaroo binary not found after build. See $LOG"
  exit 1
fi

mkdir -p "$REPO/bin"
ln -sf "$(realpath "$BIN")" "$REPO/bin/rckangaroo"
export PATH="$REPO/bin:$PATH"
echo "OK: $($REPO/bin/rckangaroo 2>&1 | head -3 || true)"
echo "Binary: $REPO/bin/rckangaroo"
echo "=== Setup complete ==="
