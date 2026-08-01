#!/usr/bin/env bash
# Run GPU D1 configs via RCKangaroo or PSCKangaroo.
set -euo pipefail

REPO="${REPO:-$(cd "$(dirname "$0")/.." && pwd)}"
CONFIG_DIR="${CONFIG_DIR:-$REPO/output/ctheory_gpu_d1}"
SOLVED="${SOLVED:-$REPO/output/SOLVED.txt}"
START="${1:-0}"
END="${2:-47}"
GPU="${3:-}"
SOLVER="${SOLVER:-rckangaroo}"
MAX="${MAX:-0}"

if [[ "$SOLVER" == "psckangaroo" ]]; then
  SOLVER_DIR="${SOLVER_DIR:-$REPO/vendor/PSCKangaroo}"
else
  SOLVER_DIR="${SOLVER_DIR:-$REPO/vendor/RCKangaroo}"
fi

if [[ -n "$GPU" ]] && [[ "$GPU" != "all" ]]; then
  export CUDA_VISIBLE_DEVICES="$GPU"
  GPU_FLAG="--gpu $GPU"
else
  GPU_FLAG=""
fi
export PATH="$REPO/bin:${PATH:-}"

if ! command -v "$SOLVER" &>/dev/null; then
  echo "Solver '$SOLVER' not found. Run: REPO=$REPO bash scripts/setup_${SOLVER}_local.sh"
  exit 1
fi
shopt -s nullglob
files=("$CONFIG_DIR"/p135_d1_*.txt)
TOTAL=${#files[@]}

for ((idx=START; idx<=END && idx<TOTAL; idx++)); do
  [[ -f "$SOLVED" ]] && grep -q private_key "$SOLVED" && exit 0
  cfg="${files[$idx]}"
  echo "--- GPU D1 config $idx: $(basename "$cfg") ---"
  max_arg=""
  [[ "$MAX" != "0" ]] && max_arg="--max $MAX"
  cmd=$(python3 "$REPO/vultr/rckangaroo_cmd.py" "$cfg" --solver "$SOLVER" $GPU_FLAG $max_arg)
  echo "CMD: $cmd"

  # RCKangaroo/PSCKangaroo both write a singleton RESULTS.TXT on a hit. A stale
  # file left over from a prior run or a copied build directory produces a false
  # positive, so wipe it before each fresh config.
  rm -f "$SOLVER_DIR/RESULTS.TXT" "$REPO/RESULTS.TXT" /root/PSCKangaroo/RESULTS.TXT /root/RCKangaroo/RESULTS.TXT

  if (cd "$SOLVER_DIR" && eval "$cmd"); then
    for rf in "$SOLVER_DIR/RESULTS.TXT" "$REPO/RESULTS.TXT" /root/PSCKangaroo/RESULTS.TXT /root/RCKangaroo/RESULTS.TXT; do
      if [[ -f "$rf" ]]; then
        if python3 "$REPO/scripts/recover_k135_from_d1.py" -f "$rf" -o "$SOLVED"; then
          python3 "$REPO/vultr/verify_solution.py" "$SOLVED" && exit 0
        fi
        # Remove processed (or rejected) result files so the next slot doesn’t
        # trip over them again.
        rm -f "$rf"
      fi
    done
  fi
done
