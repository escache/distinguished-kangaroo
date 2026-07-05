#!/usr/bin/env bash
# One-shot bootstrap for Vultr GPU Bare Metal (paste after SSH login)
set -euo pipefail

echo "=== C-Theory #135 Vultr bootstrap ==="

apt-get update -qq
apt-get install -y -qq git python3 build-essential

REPO="${REPO:-/root/distinguished-kangaroo}"
if [[ ! -d "$REPO" ]]; then
  git clone https://github.com/escache/distinguished-kangaroo.git "$REPO"
fi
cd "$REPO"
git fetch origin cursor/ctheory-speedup-0faf
git checkout cursor/ctheory-speedup-0faf

nvidia-smi || { echo "No GPU driver — pick a CUDA GPU image"; exit 1; }

bash vultr/setup_rckangaroo.sh

NGPU=$(nvidia-smi -L | wc -l)
echo "Detected $NGPU GPU(s)"

if [[ "$NGPU" -ge 2 ]]; then
  echo "Starting multi-GPU run..."
  bash vultr/run_all_gpus.sh "$NGPU"
else
  echo "Starting single-GPU run (configs 0-49)..."
  bash vultr/run_phase3_batch.sh 0 49 0
fi
