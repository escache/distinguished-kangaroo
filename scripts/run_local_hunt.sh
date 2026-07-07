#!/usr/bin/env bash
# Local puzzle #135 hunt — TRAILING-prime C-Theory GPU D1 slot (or CPU smoke).
#
# Usage:
#   bash scripts/run_local_hunt.sh              # minimal tier (1 slot, ~4–16h GPU)
#   bash scripts/run_local_hunt.sh focus        # focus tier (96 slots)
#   bash scripts/run_local_hunt.sh anchor       # D1±40b around TRAILING splice (~2^21 ops)
#   bash scripts/run_local_hunt.sh minimal 0 0 0   # tier, start_idx, end_idx, gpu_id
#   bash scripts/run_local_hunt.sh --cpu-smoke  # CPU self-test only (won't solve)
set -euo pipefail

REPO="${REPO:-$(cd "$(dirname "$0")/.." && pwd)}"
cd "$REPO"

TIER="${1:-minimal}"
CPU_SMOKE=false
if [[ "${1:-}" == "--cpu-smoke" ]]; then
  CPU_SMOKE=true
  TIER=minimal
fi

START="${2:-0}"
END="${3:-0}"
GPU="${4:-0}"

if [[ "$TIER" == "anchor" ]]; then
  CONFIG_DIR="$REPO/output/ctheory_gpu_d1_anchor"
  SOLVED="$REPO/output/SOLVED.txt"
  export PATH="$REPO/bin:${PATH:-}"
  log() { echo "[$(date +%H:%M:%S)] $*"; }
  log "=== D1-anchor hunt (TRAILING splice, ±40b, ~2^21 ops) ==="
  python3 "$REPO/scripts/export_d1_anchor.py" 40
  CFG="$CONFIG_DIR/p135_d1_anchor_pm40b.txt"
  if ! command -v nvidia-smi &>/dev/null; then
    echo "No GPU — anchor window is CPU/GPU feasible (~minutes on GPU, ~hours CPU)"
    python3 "$REPO/vultr/rckangaroo_cmd.py" "$CFG" --gpu 0
    exit 1
  fi
  command -v rckangaroo &>/dev/null || bash "$REPO/scripts/setup_rckangaroo_local.sh"
  export PATH="$REPO/bin:$PATH"
  cmd=$(python3 "$REPO/vultr/rckangaroo_cmd.py" "$CFG" --gpu 0)
  log "CMD: $cmd"
  RC_DIR="${RC_DIR:-$REPO/vendor/RCKangaroo}"
  (cd "$RC_DIR" && eval "$cmd") && python3 "$REPO/vultr/verify_solution.py" "$SOLVED" 2>/dev/null || true
  exit 0
fi

CONFIG_DIR="$REPO/output/ctheory_gpu_d1"
SOLVED="$REPO/output/SOLVED.txt"
export PATH="$REPO/bin:${PATH:-}"

log() { echo "[$(date +%H:%M:%S)] $*"; }

log "=== Puzzle #135 local hunt ==="
log "tier=$TIER  repo=$REPO"

# 1. Validate pipeline
log "Running C-Theory self-test (#130)..."
python3 analyze_ctheory_puzzle135.py --self-test

# 2. Export GPU configs
if [[ "$TIER" == "minimal" ]]; then
  python3 export_ctheory_gpu_d1.py --tier minimal -o "$CONFIG_DIR"
  END="${END:-0}"
else
  python3 export_ctheory_gpu_d1.py --tier "$TIER" -o "$CONFIG_DIR"
  END="${END:-$(( $(ls "$CONFIG_DIR"/p135_d1_*.txt 2>/dev/null | wc -l) - 1 ))}"
fi

if [[ -f "$SOLVED" ]] && grep -q private_key "$SOLVED"; then
  log "Already solved:"
  python3 vultr/verify_solution.py "$SOLVED"
  exit 0
fi

MANIFEST="$CONFIG_DIR/manifest.json"
if [[ -f "$MANIFEST" ]]; then
  python3 -c "
import json
from pathlib import Path
m = json.loads(Path('$MANIFEST').read_text())
c = m.get('cost_estimate', {})
print(f\"Slots: {m.get('count')}  ops/slot≈2^{c.get('ops_bits_per_slot', '?')}  \"
      f\"wall≈{c.get('wall_hours', '?')}h  est=\${c.get('cost_usd', '?')}\")
t = m.get('trailing', {})
print(f\"TRAILING prime: R2={t.get('r2')} C2={t.get('c2')} Δ2={t.get('delta2')}\")
"
fi

if $CPU_SMOKE; then
  log "CPU smoke (500M steps — will NOT complete D1 slot at N=135)..."
  python3 solve_puzzle135.py --tier minimal --workers "$(nproc)" --max-steps 500000000 || true
  log "CPU smoke done. For a real attempt, re-run without --cpu-smoke on a GPU machine."
  exit 0
fi

# 3. GPU path
if ! command -v nvidia-smi &>/dev/null; then
  echo ""
  echo "No NVIDIA GPU detected."
  echo "  • On a GPU machine: install CUDA drivers, then:"
  echo "      bash scripts/setup_rckangaroo_local.sh"
  echo "      bash scripts/run_local_hunt.sh $TIER"
  echo "  • CPU-only smoke test:"
  echo "      bash scripts/run_local_hunt.sh --cpu-smoke"
  exit 1
fi

nvidia-smi --query-gpu=index,name,memory.total --format=csv,noheader

if ! command -v rckangaroo &>/dev/null; then
  log "Building RCKangaroo..."
  bash "$REPO/scripts/setup_rckangaroo_local.sh"
  export PATH="$REPO/bin:$PATH"
fi

if ! command -v rckangaroo &>/dev/null; then
  echo "ERROR: rckangaroo not in PATH after setup" >&2
  exit 1
fi

log "Starting GPU D1 batch (configs $START..$END on GPU $GPU)..."
log "Monitor: tail -f $REPO/output/rckangaroo_run.log"
exec > >(tee -a "$REPO/output/rckangaroo_run.log") 2>&1

export CUDA_VISIBLE_DEVICES="$GPU"
export REPO CONFIG_DIR SOLVED

RC_DIR="${RC_DIR:-$REPO/vendor/RCKangaroo}"
shopt -s nullglob
files=("$CONFIG_DIR"/p135_d1_*.txt)
TOTAL=${#files[@]}
log "Found $TOTAL config(s) in $CONFIG_DIR"

for ((idx=START; idx<=END && idx<TOTAL; idx++)); do
  [[ -f "$SOLVED" ]] && grep -q private_key "$SOLVED" && break
  cfg="${files[$idx]}"
  log "--- slot $idx/$(($TOTAL-1)): $(basename "$cfg") ---"
  cmd=$(python3 "$REPO/vultr/rckangaroo_cmd.py" "$cfg" --gpu 0)
  log "CMD: $cmd"
  (cd "$RC_DIR" && eval "$cmd") && {
    for rf in "$REPO/RESULTS.TXT" "$REPO/vendor/RCKangaroo/RESULTS.TXT" ./RESULTS.TXT; do
      if [[ -f "$rf" ]]; then
        cp "$rf" "$SOLVED"
        python3 "$REPO/vultr/verify_solution.py" "$SOLVED" && exit 0
      fi
    done
  } || log "slot $idx finished without hit"
done

if [[ -f "$SOLVED" ]] && grep -q private_key "$SOLVED"; then
  python3 vultr/verify_solution.py "$SOLVED"
  exit 0
fi

log "No solution in slots $START..$END. Widen tier:"
log "  bash scripts/run_local_hunt.sh focus"
exit 1
