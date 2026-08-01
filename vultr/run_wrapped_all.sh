#!/usr/bin/env bash
# Parallel Wrapped CT hunt across CPU workers (correct ~2^25 phase-3 path).
# On Vultr 4×A100 bare metal, uses all CPU cores — not legacy RCKangaroo D1 export.
#
# Usage:
#   python3 export_ctheory_wrapped.py --tier focus
#   bash vultr/run_wrapped_all.sh [NUM_WORKERS]
set -euo pipefail

NUM_WORKERS="${1:-$(nproc)}"
REPO="${REPO:-$(cd "$(dirname "$0")/.." && pwd)}"
MANIFEST="${MANIFEST:-$REPO/output/ctheory_wrapped/manifest.json}"
LOG_DIR="${LOG_DIR:-$REPO/output/vultr_wrapped}"
SOLVED="${SOLVED:-$REPO/output/SOLVED.txt}"

mkdir -p "$LOG_DIR"

if [[ ! -f "$MANIFEST" ]]; then
  echo "Exporting focus tier manifest..."
  python3 "$REPO/export_ctheory_wrapped.py" --tier "${TIER:-focus}" -o "$(dirname "$MANIFEST")"
fi

TOTAL=$(python3 -c "import json; print(len(json.load(open('$MANIFEST'))['slots']))")
PER=$(( (TOTAL + NUM_WORKERS - 1) / NUM_WORKERS ))

echo "Wrapped CT parallel hunt: $TOTAL slots, $NUM_WORKERS workers (~$PER slots each)"
echo "Logs: $LOG_DIR/"
echo "NOTE: Uses Wrapped CT (~2^25/slot), not legacy D1 RCKangaroo (~2^45)"

PIDS=()
for w in $(seq 0 $((NUM_WORKERS - 1))); do
  START=$(( w * PER ))
  END=$(( START + PER - 1 ))
  [[ $END -ge $TOTAL ]] && END=$((TOTAL - 1))
  [[ $START -ge $TOTAL ]] && break

  bash "$REPO/vultr/run_wrapped_batch.sh" "$START" "$END" "$w" &
  PIDS+=($!)
done

echo "Workers: ${PIDS[*]}"
echo "Monitor: tail -f $LOG_DIR/w0.log"

FAIL=0
for pid in "${PIDS[@]}"; do
  wait "$pid" || FAIL=1
done

if [[ -f "$SOLVED" ]] && grep -q "private_key=" "$SOLVED"; then
  echo "=== SOLVED ==="
  cat "$SOLVED"
  python3 "$REPO/vultr/verify_solution.py" "$SOLVED" || true
  exit 0
fi

echo "No solution yet — check $LOG_DIR/"
exit "$FAIL"
