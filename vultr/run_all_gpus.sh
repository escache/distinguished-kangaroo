#!/usr/bin/env bash
# Run all 50 Phase-3 configs across N GPUs on one Vultr Bare Metal box (e.g. 4×A100).
# Usage: bash vultr/run_all_gpus.sh [NUM_GPUS]
set -euo pipefail

NUM_GPUS="${1:-4}"
REPO="${REPO:-$(cd "$(dirname "$0")/.." && pwd)}"
CONFIG_DIR="$REPO/output/ctheory_phase3"
LOG_DIR="$REPO/output/vultr_workers"
SOLVED="$REPO/output/SOLVED.txt"
SOLVER="${SOLVER:-rckangaroo}"

mkdir -p "$LOG_DIR"

if ! command -v "$SOLVER" &>/dev/null; then
  echo "Run: bash vultr/setup_${SOLVER}.sh"
  exit 1
fi

# Split 50 configs across GPUs
TOTAL=50
PER=$(( (TOTAL + NUM_GPUS - 1) / NUM_GPUS ))

echo "Launching $NUM_GPUS workers, ~$PER configs each"

PIDS=()
for gpu in $(seq 0 $((NUM_GPUS - 1))); do
  START=$(( gpu * PER ))
  END=$(( START + PER - 1 ))
  [[ $END -ge $TOTAL ]] && END=$((TOTAL - 1))
  [[ $START -ge $TOTAL ]] && break

  (
    export CUDA_VISIBLE_DEVICES="$gpu"
    export SOLVER
    export PATH="$REPO/bin:${PATH:-}"
    exec >"$LOG_DIR/gpu${gpu}.log" 2>&1
    echo "GPU $gpu: configs $START-$END solver=$SOLVER"
    bash "$REPO/vultr/run_phase3_batch.sh" "$START" "$END"
  ) &
  PIDS+=($!)
done

echo "Workers: ${PIDS[*]}"
echo "Monitor: tail -f $LOG_DIR/gpu0.log"

FAIL=0
for pid in "${PIDS[@]}"; do
  wait "$pid" || FAIL=1
done

# Collect RESULTS.TXT from solver cwd
if [[ "$SOLVER" == "psckangaroo" ]]; then
  solver_dirs=("$REPO/vendor/PSCKangaroo" /root/PSCKangaroo)
else
  solver_dirs=("$REPO/vendor/RCKangaroo" /root/RCKangaroo)
fi
for d in "${solver_dirs[@]}"; do
  f="$d/RESULTS.TXT"
  if [[ -f "$f" ]]; then
    echo "=== $SOLVER RESULTS ==="
    cat "$f"
    cp "$f" "$SOLVED"
    python3 "$REPO/vultr/verify_solution.py" "$SOLVED" || true
    exit 0
  fi
done

echo "No RESULTS.TXT yet — check $LOG_DIR/"
exit "$FAIL"
