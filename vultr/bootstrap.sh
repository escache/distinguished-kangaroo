#!/usr/bin/env bash
# One-shot bootstrap for Vultr GPU Bare Metal (paste after SSH login)
set -euo pipefail

echo "=== C-Theory #135 Vultr bootstrap (Wrapped CT) ==="

apt-get update -qq
apt-get install -y -qq git python3 python3-pip build-essential

REPO="${REPO:-/root/distinguished-kangaroo}"
if [[ ! -d "$REPO" ]]; then
  git clone https://github.com/escache/distinguished-kangaroo.git "$REPO"
fi
cd "$REPO"
git fetch origin cursor/ctheory-speedup-0faf
git checkout cursor/ctheory-speedup-0faf

pip3 install -q coincurve

nvidia-smi || echo "WARN: no GPU driver (CPU-only wrapped hunt still works)"

TIER="${TIER:-focus}"
echo "Exporting Wrapped CT manifest (tier=$TIER)..."
python3 export_ctheory_wrapped.py --tier "$TIER"

NUM_WORKERS="${NUM_WORKERS:-$(nproc)}"
echo "Starting Wrapped CT parallel hunt ($NUM_WORKERS CPU workers)..."
echo "NOTE: Correct algorithm is Wrapped CT (~2^25/slot), not legacy RCKangaroo D1 (~2^45)."
bash vultr/run_wrapped_all.sh "$NUM_WORKERS"
