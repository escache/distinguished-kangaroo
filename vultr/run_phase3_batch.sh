#!/usr/bin/env bash
# Run C-Theory Phase-3 kangaroo configs on one GPU (RCKangaroo).
# Usage: ./run_phase3_batch.sh [START_IDX] [END_IDX]
set -euo pipefail

START="${1:-0}"
END="${2:-49}"
REPO="${REPO:-$(cd "$(dirname "$0")/.." && pwd)}"
CONFIG_DIR="${CONFIG_DIR:-$REPO/output/ctheory_phase3}"
MANIFEST="${MANIFEST:-$CONFIG_DIR/manifest.json}"
LOG="${LOG:-$REPO/output/vultr_phase3.log}"
SOLVED="${SOLVED:-$REPO/output/SOLVED.txt}"
RC="${RC:-rckangaroo}"

mkdir -p "$(dirname "$LOG")"
exec >>"$LOG" 2>&1

echo "=== Phase-3 batch GPU=$(hostname) configs $START-$END $(date -Iseconds) ==="

if ! command -v "$RC" &>/dev/null; then
  echo "ERROR: $RC not in PATH — run vultr/setup_rckangaroo.sh first"
  exit 1
fi

if [[ ! -f "$MANIFEST" ]]; then
  echo "ERROR: missing $MANIFEST"
  exit 1
fi

# Parse manifest with python (no jq dependency)
run_config() {
  local idx="$1"
  local cfg_file d1_lo d1_hi q_hex
  read -r cfg_file d1_lo d1_hi q_hex < <(
    python3 - "$MANIFEST" "$idx" <<'PY'
import json, sys
m = json.load(open(sys.argv[1]))
i = int(sys.argv[2])
c = m["configs"][i]
files = m.get("files", [])
path = files[i] if i < len(files) else ""
print(path, hex(c["d1_lo"]), hex(c["d1_hi"]), c["q"])
PY
  )
  if [[ -z "$cfg_file" || ! -f "$REPO/$cfg_file" ]]; then
  cfg_file="$CONFIG_DIR/puzzle135_ctheory_p3_$(printf '%04d' "$idx")_"*
  cfg_file=$(ls $cfg_file 2>/dev/null | head -1)
  fi
  if [[ ! -f "$cfg_file" ]]; then
    echo "SKIP config $idx — file not found"
    return 0
  fi

  d1_lo=$(sed -n '1p' "$cfg_file")
  d1_hi=$(sed -n '2p' "$cfg_file")
  q_hex=$(sed -n '3p' "$cfg_file")

  echo "--- [$idx] $(basename "$cfg_file") range=$d1_lo..$d1_hi ---"
  local t0=$SECONDS

  # RCKangaroo CLI (adjust flags if your build differs)
  if "$RC" -gpu -range "$d1_lo" "$d1_hi" -pub "$q_hex" 2>&1 | tee -a "$LOG.rc.$idx"; then
    :
  fi

  # Check for RCKangaroo solution output patterns
  if grep -qiE 'privkey|private|found|solution' "$LOG.rc.$idx" 2>/dev/null; then
    echo "POSSIBLE HIT config $idx — inspect $LOG.rc.$idx"
    grep -iE 'privkey|private|found|solution' "$LOG.rc.$idx" | tee -a "$SOLVED"
  fi

  echo "Config $idx done in $((SECONDS - t0))s"
}

for idx in $(seq "$START" "$END"); do
  if [[ -f "$SOLVED" ]] && grep -q "private_key" "$SOLVED" 2>/dev/null; then
    echo "Already solved — stopping"
    exit 0
  fi
  run_config "$idx" || true
done

echo "=== Batch $START-$END complete $(date -Iseconds) ==="
