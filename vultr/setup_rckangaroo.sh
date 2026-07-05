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

cd "$RC_DIR"
# RCKangaroo build — adjust if upstream Makefile differs
if [[ -f Makefile ]]; then
  make clean 2>/dev/null || true
  make -j"$(nproc)"
elif [[ -f build.sh ]]; then
  bash build.sh
else
  echo "Check RCKangaroo repo for build instructions: $RC_DIR"
  ls -la
fi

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
