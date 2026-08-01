#!/usr/bin/env bash
# Run Wrapped CT slots [START..END] from manifest (correct ~2^25 algorithm).
# Usage: bash vultr/run_wrapped_batch.sh [START] [END] [WORKER_ID]
set -euo pipefail

START="${1:-0}"
END="${2:-49}"
WORKER_ID="${3:-0}"
REPO="${REPO:-$(cd "$(dirname "$0")/.." && pwd)}"
MANIFEST="${MANIFEST:-$REPO/output/ctheory_wrapped/manifest.json}"
LOG="${LOG:-$REPO/output/vultr_wrapped/w${WORKER_ID}.log}"
SOLVED="${SOLVED:-$REPO/output/SOLVED.txt}"

mkdir -p "$(dirname "$LOG")"
exec >>"$LOG" 2>&1

echo "=== Wrapped CT batch worker=$WORKER_ID slots $START-$END $(date -Iseconds) ==="

if [[ ! -f "$MANIFEST" ]]; then
  echo "ERROR: missing $MANIFEST — run: python3 export_ctheory_wrapped.py --tier focus"
  exit 1
fi

TOTAL=$(python3 -c "import json; print(len(json.load(open('$MANIFEST'))['slots']))")
echo "Manifest slots: $TOTAL"

for id in $(seq "$START" "$END"); do
  if [[ -f "$SOLVED" ]] && grep -q "private_key=" "$SOLVED"; then
    echo "Already solved — stop"
    exit 0
  fi
  if [[ "$id" -ge "$TOTAL" ]]; then
    echo "slot $id >= $TOTAL — done"
    break
  fi

  echo "--- slot $id ---"
  t0=$SECONDS
  if python3 "$REPO/vultr/run_wrapped_slot.py" --manifest "$MANIFEST" --slot-id "$id" --solved "$SOLVED"; then
    echo "=== SOLVED slot $id in $((SECONDS - t0))s ==="
    python3 "$REPO/vultr/verify_solution.py" "$SOLVED" || true
    exit 0
  fi
  echo "slot $id miss in $((SECONDS - t0))s"
done

echo "=== Batch $START-$END complete ==="
