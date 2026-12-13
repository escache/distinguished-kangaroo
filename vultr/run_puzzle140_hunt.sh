#!/usr/bin/env bash
# GPU D1 hunt for puzzle #140 (or PUZZLE=N).
set -euo pipefail

REPO="${REPO:-$(cd "$(dirname "$0")/.." && pwd)}"
PUZZLE="${PUZZLE:-140}"
CONFIG_DIR="${CONFIG_DIR:-$REPO/output/ctheory_gpu_d1_p${PUZZLE}}"
SOLVED="${SOLVED:-$REPO/output/SOLVED.txt}"
MANIFEST="${MANIFEST:-$CONFIG_DIR/manifest.json}"
START="${1:-0}"
END="${2:-}"
GPU="${3:-0}"
NUM_GPUS="${NUM_GPUS:-8}"
SOLVER="${SOLVER:-rckangaroo}"

if [[ "$SOLVER" == "psckangaroo" ]]; then
  SOLVER_DIR="${SOLVER_DIR:-$REPO/vendor/PSCKangaroo}"
else
  SOLVER_DIR="${SOLVER_DIR:-$REPO/vendor/RCKangaroo}"
fi

if ! command -v "$SOLVER" &>/dev/null; then
  echo "Run: bash vultr/setup_${SOLVER}.sh"
  exit 1
fi

export CUDA_VISIBLE_DEVICES="$GPU"
export PATH="$REPO/bin:${PATH:-}"
shopt -s nullglob
files=("$CONFIG_DIR"/p${PUZZLE}_d1_*.txt)
TOTAL=${#files[@]}

if [[ "$TOTAL" -eq 0 ]]; then
  echo "No configs in $CONFIG_DIR — run:"
  echo "  python3 scripts/run_puzzle140.py"
  echo "  # or: python3 scripts/run_puzzle140.py narrow --gpus $NUM_GPUS"
  exit 1
fi

if [[ -z "$END" ]]; then
  END=$((TOTAL - 1))
fi

echo "Puzzle #$PUZZLE  configs=$TOTAL  slots $START..$END  GPU=$GPU  solver=$SOLVER"

for ((idx=START; idx<=END && idx<TOTAL; idx++)); do
  [[ -f "$SOLVED" ]] && grep -q "puzzle=${PUZZLE}" "$SOLVED" 2>/dev/null && exit 0
  cfg="${files[$idx]}"
  echo "--- GPU D1 config $idx: $(basename "$cfg") ---"
  cmd=$(python3 "$REPO/vultr/rckangaroo_cmd.py" "$cfg" --solver "$SOLVER" --gpu 0)
  echo "CMD: $cmd"
  (cd "$SOLVER_DIR" && eval "$cmd") && {
    for rf in "$SOLVER_DIR/RESULTS.TXT" "$REPO/RESULTS.TXT" /root/PSCKangaroo/RESULTS.TXT /root/RCKangaroo/RESULTS.TXT; do
      if [[ -f "$rf" ]] && python3 "$REPO/scripts/recover_k_from_d1.py" \
          --puzzle "$PUZZLE" --manifest "$MANIFEST" --config-index "$idx" \
          -f "$rf" -o "$SOLVED"; then
        python3 "$REPO/vultr/verify_solution.py" --puzzle "$PUZZLE" "$SOLVED" && exit 0
      fi
    done
  } || true
done

echo "Batch complete. Parallel example (${NUM_GPUS} GPUs):"
echo "  for g in \$(seq 0 $((NUM_GPUS - 1))); do"
echo "    PUZZLE=$PUZZLE GPU=\$g bash $0 $START $END \$g &"
echo "  done"
