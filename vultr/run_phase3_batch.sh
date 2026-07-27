#!/usr/bin/env bash
# Run C-Theory Phase-3 configs on one GPU (RCKangaroo or PSCKangaroo).
# Usage: ./run_phase3_batch.sh [START_IDX] [END_IDX] [GPU_ID]
set -euo pipefail

START="${1:-0}"
END="${2:-49}"
GPU_ID="${3:-0}"
REPO="${REPO:-$(cd "$(dirname "$0")/.." && pwd)}"
CONFIG_DIR="${CONFIG_DIR:-$REPO/output/ctheory_phase3}"
LOG="${LOG:-$REPO/output/vultr_phase3.log}"
SOLVED="${SOLVED:-$REPO/output/SOLVED.txt}"
SOLVER="${SOLVER:-rckangaroo}"

mkdir -p "$(dirname "$LOG")"
exec >>"$LOG" 2>&1

echo "=== Phase-3 batch host=$(hostname) solver=$SOLVER gpu=$GPU_ID configs $START-$END $(date -Iseconds) ==="

export CUDA_VISIBLE_DEVICES="$GPU_ID"
export PATH="$REPO/bin:${PATH:-}"

if [[ "$SOLVER" == "psckangaroo" ]]; then
  SOLVER_DIR="${SOLVER_DIR:-$REPO/vendor/PSCKangaroo}"
else
  SOLVER_DIR="${SOLVER_DIR:-$REPO/vendor/RCKangaroo}"
fi

if ! command -v "$SOLVER" &>/dev/null; then
  echo "ERROR: $SOLVER not in PATH — run vultr/setup_${SOLVER}.sh"
  exit 1
fi

run_config() {
  local idx="$1"
  local cfg_file
  cfg_file=$(ls "$CONFIG_DIR"/puzzle135_ctheory_p3_$(printf '%04d' "$idx")_*.txt 2>/dev/null | head -1)
  if [[ ! -f "$cfg_file" ]]; then
    echo "SKIP config $idx"
    return 0
  fi

  local cmd
  cmd=$(python3 "$REPO/vultr/rckangaroo_cmd.py" "$cfg_file" --solver "$SOLVER" --gpu 0)

  echo "--- [$idx] $(basename "$cfg_file") ---"
  echo "CMD: $cmd"
  local t0=$SECONDS
  local out="$REPO/output/vultr_phase3_${idx}.log"

  mkdir -p "$SOLVER_DIR"
  (cd "$SOLVER_DIR" && eval "$cmd") 2>&1 | tee "$out"

  for rf in "$SOLVER_DIR/RESULTS.TXT" "$REPO/RESULTS.TXT" /root/PSCKangaroo/RESULTS.TXT /root/RCKangaroo/RESULTS.TXT ./RESULTS.TXT; do
    if [[ -f "$rf" ]]; then
      echo "*** HIT in $rf ***"
      cat "$rf" | tee "$SOLVED"
      return 0
    fi
  done

  echo "Config $idx done in $((SECONDS - t0))s"
}

for idx in $(seq "$START" "$END"); do
  if [[ -f "$SOLVED" ]] && grep -qiE 'priv|key|found' "$SOLVED"; then
    echo "Solved — stop"
    exit 0
  fi
  run_config "$idx" && [[ -f "$SOLVED" ]] && exit 0
done

echo "=== Batch $START-$END complete ==="
