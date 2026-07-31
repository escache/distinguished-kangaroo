#!/usr/bin/env bash
# Build RCKangaroo on Ubuntu GPU instance (external RTX 4090/5090 provider / CUDA).
set -euo pipefail

RC_DIR="${RC_DIR:-/root/RCKangaroo}"
LOG="${LOG:-/root/rckangaroo_build.log}"

exec > >(tee -a "$LOG") 2>&1
echo "=== RCKangaroo setup $(date -Iseconds) ==="

export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq git build-essential cmake wget

if ! command -v nvidia-smi &>/dev/null; then
  echo "WARNING: nvidia-smi not found. Use a CUDA GPU image or install drivers manually."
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

# RCKangaroo writes a singleton RESULTS.TXT on a hit. A stale one from a prior
# run or a copied build directory will otherwise be re-processed as a false hit.
rm -f "$RC_DIR/RESULTS.TXT"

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

ln -sf "$(realpath "$BIN")" /usr/local/bin/rckangaroo
echo "OK: $(rckangaroo 2>&1 | head -3 || true)"
echo "=== Setup complete ==="
