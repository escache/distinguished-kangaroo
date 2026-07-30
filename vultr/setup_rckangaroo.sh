#!/usr/bin/env bash
# Build RCKangaroo on Ubuntu GPU instance (external RTX 4090 provider / CUDA).
# Vultr does not currently list an RTX 4090 plan.
set -euo pipefail

RC_DIR="${RC_DIR:-/root/RCKangaroo}"
LOG="${LOG:-/root/rckangaroo_build.log}"

exec > >(tee -a "$LOG") 2>&1
echo "=== RCKangaroo setup $(date -Iseconds) ==="

export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq git build-essential wget

# CUDA — skip if nvidia-smi already works
if ! command -v nvidia-smi &>/dev/null; then
  echo "WARNING: nvidia-smi not found. Use a Vultr CUDA GPU image or install drivers manually."
else
  nvidia-smi || true
fi

if [[ ! -d "$RC_DIR" ]]; then
  git clone --depth 1 https://github.com/RetiredC/RCKangaroo.git "$RC_DIR"
fi

cd "$RC_DIR"

# Find CUDA and the actual compiler binary. RCKangaroo's Makefile hardcodes
# NVCC with :=, so CUDA_PATH alone does not select the compiler.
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
CUDA_PATH="$(dirname "$(dirname "$NVCC")")"
export CUDA_PATH
export PATH="$(dirname "$NVCC"):$PATH"
echo "Using CUDA compiler: $NVCC"
echo "Using CUDA path: $CUDA_PATH"

CUDA_VERSION="$("$NVCC" --version | sed -n 's/.*release \([0-9][0-9.]*\).*/\1/p' | tail -1)"
if [[ -z "$CUDA_VERSION" ]]; then
  echo "ERROR: could not determine CUDA version from $NVCC --version."
  exit 1
fi
NVCCFLAGS="-O3 -gencode=arch=compute_89,code=compute_89 -gencode=arch=compute_86,code=compute_86 -gencode=arch=compute_75,code=compute_75 -gencode=arch=compute_61,code=compute_61"
if [[ "$(printf '%s\n' "$CUDA_VERSION" "11.8" | sort -V | head -1)" != "11.8" ]]; then
  echo "WARNING: CUDA $CUDA_VERSION is older than 11.8; dropping compute_89."
  echo "WARNING: Ada/RTX 4090 targets will not be generated."
  NVCCFLAGS="-O3 -gencode=arch=compute_86,code=compute_86 -gencode=arch=compute_75,code=compute_75 -gencode=arch=compute_61,code=compute_61"
fi

make clean 2>/dev/null || true
make -j"$(nproc)" NVCC="$NVCC" CUDA_PATH="$CUDA_PATH" NVCCFLAGS="$NVCCFLAGS"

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

ln -sf "$(realpath "$BIN")" /usr/local/bin/rckangaroo
echo "OK: $(rckangaroo 2>&1 | head -3 || true)"
echo "=== Setup complete ==="
