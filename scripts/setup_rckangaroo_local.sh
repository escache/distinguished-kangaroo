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

export DEBIAN_FRONTEND=noninteractive
if command -v apt-get &>/dev/null; then
  apt-get update -qq
  apt-get install -y -qq git build-essential cmake
fi

if ! command -v nvidia-smi &>/dev/null; then
  echo "WARNING: nvidia-smi not found — install NVIDIA drivers + CUDA toolkit first."
else
  nvidia-smi || true
fi

if [[ -d "$RC_DIR" && ! -f "$RC_DIR/CMakeLists.txt" ]]; then
  echo "Removing stale RCKangaroo checkout (pre-CMake) at $RC_DIR"
  rm -rf "$RC_DIR"
fi
if [[ ! -d "$RC_DIR" ]]; then
  git clone --depth 1 https://github.com/RetiredC/RCKangaroo.git "$RC_DIR"
fi

cd "$RC_DIR"

NVCC="$(command -v nvcc || true)"
if [[ -z "$NVCC" ]]; then
  mapfile -t CUDA_NVCCS < <(compgen -G "/usr/local/cuda*/bin/nvcc" | sort -V)
  if ((${#CUDA_NVCCS[@]})); then
    NVCC="${CUDA_NVCCS[-1]}"
  fi
fi
if [[ -z "$NVCC" ]]; then
  echo "ERROR: nvcc not found. Install CUDA or add nvcc to PATH."
  exit 1
fi
NVCC="$(readlink -f "$NVCC")"
CUDA_ROOT="$(dirname "$(dirname "$NVCC")")"
export PATH="$(dirname "$NVCC"):$PATH"
echo "Using CUDA compiler: $NVCC"
echo "Using CUDA root: $CUDA_ROOT"

rm -rf build
cmake -S . -B build \
  -DCMAKE_BUILD_TYPE=Release \
  -DCUDAToolkit_ROOT="$CUDA_ROOT" \
  -DCMAKE_CUDA_COMPILER="$NVCC"
cmake --build build -j"$(nproc)"

BIN=""
for candidate in build/bin/rckangaroo ./build/bin/rckangaroo ./rckangaroo ./RCKangaroo; do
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
