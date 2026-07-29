#!/usr/bin/env bash
# Build RCKangaroo on Ubuntu GPU instance (Vultr RTX 4090 / CUDA)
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

# RCKangaroo writes a singleton RESULTS.TXT on a hit. A stale one from a prior
# run or a copied build directory will otherwise be re-processed as a false hit.
rm -f "$RC_DIR/RESULTS.TXT"

cd "$RC_DIR"

# Find CUDA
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

ln -sf "$(realpath "$BIN")" /usr/local/bin/rckangaroo
echo "OK: $(rckangaroo 2>&1 | head -3 || true)"
echo "=== Setup complete ==="
