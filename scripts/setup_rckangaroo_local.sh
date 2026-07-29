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

# Upstream ships gencode for compute 61/75/86/89 only, so cards like A100 (80) and
# H100 (90) would run JIT-compiled sm_75 PTX. Build natively for what's installed.
CUDA_ARCH="${CUDA_ARCH:-}"
if [[ -z "$CUDA_ARCH" ]] && command -v nvidia-smi &>/dev/null; then
  CUDA_ARCH=$(nvidia-smi --query-gpu=compute_cap --format=csv,noheader 2>/dev/null \
    | head -1 | tr -d '. ')
fi

# Upstream v4 dropped the Makefile for CMake; keep the old path for pinned checkouts.
if [[ -f CMakeLists.txt ]]; then
  command -v cmake &>/dev/null || { echo "ERROR: cmake required (apt-get install -y cmake)"; exit 1; }
  cmake -S . -B build \
    -DCMAKE_BUILD_TYPE=Release \
    -DCUDAToolkit_ROOT="${CUDA_PATH:-/usr/local/cuda}" \
    -DCMAKE_CUDA_COMPILER="${CUDA_PATH:-/usr/local/cuda}/bin/nvcc" \
    ${CUDA_ARCH:+-DCMAKE_CUDA_ARCHITECTURES="$CUDA_ARCH"}
  cmake --build build -j"$(nproc)"
else
  make clean 2>/dev/null || true
  make -j"$(nproc)" CUDA_PATH="${CUDA_PATH:-/usr/local/cuda}"
fi

BIN=""
for candidate in ./build/bin/rckangaroo ./rckangaroo ./RCKangaroo ./bin/rckangaroo; do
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
