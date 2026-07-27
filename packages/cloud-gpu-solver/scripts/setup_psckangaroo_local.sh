#!/usr/bin/env bash
# Build PSCKangaroo (faster RCKangaroo fork) for local GPU hunt.
set -euo pipefail

REPO="${REPO:-$(cd "$(dirname "$0")/.." && pwd)}"
PSC_DIR="${PSC_DIR:-$REPO/vendor/PSCKangaroo}"
LOG="${LOG:-$REPO/output/psckangaroo_build.log}"

mkdir -p "$(dirname "$LOG")"
exec > >(tee -a "$LOG") 2>&1
echo "=== Local PSCKangaroo setup $(date -Iseconds) ==="
echo "REPO=$REPO"
echo "PSC_DIR=$PSC_DIR"

if ! command -v nvidia-smi &>/dev/null; then
  echo "WARNING: nvidia-smi not found — install NVIDIA drivers + CUDA toolkit first."
  echo "  Ubuntu: https://developer.nvidia.com/cuda-downloads"
else
  nvidia-smi || true
fi

# Pick a sensible sm_XX default from the installed GPU; override with GPU_ARCH env.
GPU_ARCH="${GPU_ARCH:-}"
if [[ -z "$GPU_ARCH" ]] && command -v nvidia-smi &>/dev/null; then
  gpu_name=$(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null | head -1 || true)
  echo "Detected GPU: $gpu_name"
  case "$gpu_name" in
    *"RTX 30"[60-90]*|*"RTX 3090"*) GPU_ARCH="-gencode=arch=compute_86,code=sm_86" ;;
    *"RTX 40"[60-90]*|*"RTX 4090"*) GPU_ARCH="-gencode=arch=compute_89,code=sm_89" ;;
    *"RTX 50"[70-90]*) GPU_ARCH="-gencode=arch=compute_120,code=sm_120" ;;
    *"A100"*) GPU_ARCH="-gencode=arch=compute_80,code=sm_80" ;;
    *"A10"*) GPU_ARCH="-gencode=arch=compute_86,code=sm_86" ;;
    *"H100"*) GPU_ARCH="-gencode=arch=compute_90,code=sm_90" ;;
    *) echo "Unknown GPU, using Makefile default (override with GPU_ARCH)." ;;
  esac
fi
if [[ -n "$GPU_ARCH" ]]; then
  echo "Using GPU_ARCH=$GPU_ARCH"
fi

if [[ ! -d "$PSC_DIR" ]]; then
  git clone --depth 1 https://github.com/pscamillo/PSCKangaroo.git "$PSC_DIR"
fi

cd "$PSC_DIR"

# Make CUDA toolchain discoverable
if [[ -d /usr/local/cuda ]]; then
  export CUDA_PATH=/usr/local/cuda
  export CUDA_HOME=/usr/local/cuda
elif compgen -G "/usr/local/cuda-*" >/dev/null; then
  CUDA_PATH=$(ls -d /usr/local/cuda-* 2>/dev/null | tail -1)
  export CUDA_PATH
  export CUDA_HOME="$CUDA_PATH"
fi
export PATH="${CUDA_HOME:-/usr/local/cuda}/bin:$PATH"

make clean 2>/dev/null || true
make -j"$(nproc)" ${GPU_ARCH:+GPU_ARCH="$GPU_ARCH"}

BIN=""
for candidate in ./psckangaroo ./PSCKangaroo ./bin/psckangaroo; do
  if [[ -x "$candidate" ]]; then
    BIN="$candidate"
    break
  fi
done

if [[ -z "$BIN" ]]; then
  echo "ERROR: psckangaroo binary not found after build. See $LOG"
  exit 1
fi

mkdir -p "$REPO/bin"
ln -sf "$(realpath "$BIN")" "$REPO/bin/psckangaroo"
export PATH="$REPO/bin:$PATH"
echo "OK: $($REPO/bin/psckangaroo 2>&1 | head -3 || true)"
echo "Binary: $REPO/bin/psckangaroo"
echo "=== Setup complete ==="
