#!/usr/bin/env bash
# Run GPU D1 configs via RCKangaroo (honest ~2^44–46 ops/slot for #135).
set -euo pipefail

REPO="${REPO:-$(cd "$(dirname "$0")/.." && pwd)}"
CONFIG_DIR="${CONFIG_DIR:-$REPO/output/ctheory_gpu_d1}"
SOLVED="${SOLVED:-$REPO/output/SOLVED.txt}"
START="${1:-0}"
END="${2:-47}"
GPU="${3:-0}"

if ! command -v rckangaroo &>/dev/null; then
  echo "Run: bash vultr/setup_rckangaroo.sh"
  exit 1
fi

export CUDA_VISIBLE_DEVICES="$GPU"
shopt -s nullglob
files=("$CONFIG_DIR"/p135_d1_*.txt)
TOTAL=${#files[@]}

for ((idx=START; idx<=END && idx<TOTAL; idx++)); do
  [[ -f "$SOLVED" ]] && grep -q private_key "$SOLVED" && exit 0
  cfg="${files[$idx]}"
  echo "--- GPU D1 config $idx: $(basename "$cfg") ---"
  cmd=$(python3 "$REPO/vultr/rckangaroo_cmd.py" "$cfg" --gpu 0)
  echo "CMD: $cmd"
  RC_DIR="${RC_DIR:-$REPO/vendor/RCKangaroo}"
  (cd "$RC_DIR" && eval "$cmd") && {
    for rf in "$RC_DIR/RESULTS.TXT" "$REPO/RESULTS.TXT" /root/RCKangaroo/RESULTS.TXT; do
      if [[ -f "$rf" ]] && python3 "$REPO/scripts/recover_k135_from_d1.py" -f "$rf" -o "$SOLVED"; then
        python3 "$REPO/vultr/verify_solution.py" "$SOLVED" && exit 0
      fi
    done
  } || true
done
