#!/usr/bin/env bash
# D1-anchor GPU hunt (~2^21 ops, minutes on RTX 4090). Builds solver if needed.
set -euo pipefail

REPO="${REPO:-$(cd "$(dirname "$0")/.." && pwd)}"
cd "$REPO"
SOLVED="${SOLVED:-$REPO/output/SOLVED.txt}"
ANCHOR_BITS="${ANCHOR_BITS:-40}"
GPU="${GPU:-0}"
SOLVER="${SOLVER:-rckangaroo}"
LOG="${LOG:-$REPO/output/anchor_hunt.log}"

mkdir -p "$(dirname "$LOG")"
exec > >(tee -a "$LOG") 2>&1

log() { echo "[$(date +%H:%M:%S)] $*"; }

log "=== D1-anchor GPU hunt (±${ANCHOR_BITS}b) solver=$SOLVER ==="
log "repo=$REPO  gpu=$GPU"

if ! command -v nvidia-smi &>/dev/null; then
  echo "ERROR: nvidia-smi not found — use a CUDA GPU instance (Vultr 4090, RunPod, Lambda, etc.)" >&2
  exit 1
fi
nvidia-smi --query-gpu=index,name,memory.total --format=csv,noheader

# Resolve solver-specific paths
if [[ "$SOLVER" == "psckangaroo" ]]; then
  SOLVER_DIR="${SOLVER_DIR:-$REPO/vendor/PSCKangaroo}"
else
  SOLVER_DIR="${SOLVER_DIR:-$REPO/vendor/RCKangaroo}"
fi

export PATH="$REPO/bin:${PATH:-}"
if ! command -v "$SOLVER" &>/dev/null; then
  log "Building $SOLVER..."
  case "$SOLVER" in
    psckangaroo)
      PSC_DIR="$SOLVER_DIR" bash "$REPO/scripts/setup_psckangaroo_local.sh"
      ;;
    *)
      RC_DIR="$SOLVER_DIR" bash "$REPO/scripts/setup_rckangaroo_local.sh"
      ;;
  esac
fi

python3 "$REPO/scripts/export_d1_anchor.py" "$ANCHOR_BITS"
CFG="$REPO/output/ctheory_gpu_d1_anchor/p135_d1_anchor_pm${ANCHOR_BITS}b.txt"
cmd=$(python3 "$REPO/vultr/rckangaroo_cmd.py" "$CFG" --solver "$SOLVER" --gpu "$GPU")
log "CMD: $cmd"

rm -f "$SOLVER_DIR/RESULTS.TXT" "$REPO/RESULTS.TXT" 2>/dev/null || true

if (cd "$SOLVER_DIR" && eval "$cmd"); then
  for rf in "$SOLVER_DIR/RESULTS.TXT" "$REPO/RESULTS.TXT" /root/PSCKangaroo/RESULTS.TXT /root/RCKangaroo/RESULTS.TXT; do
    if [[ -f "$rf" ]]; then
      log "RESULTS: $rf"
      if python3 "$REPO/scripts/recover_k135_from_d1.py" -f "$rf" -o "$SOLVED"; then
        python3 "$REPO/vultr/verify_solution.py" "$SOLVED"
        exit 0
      fi
    fi
  done
fi

log "No verified hit in ±${ANCHOR_BITS}b anchor window."
log "Widen: ANCHOR_BITS=48 SOLVER=$SOLVER bash vultr/run_anchor_hunt.sh"
log "Full D1: SOLVER=$SOLVER bash vultr/run_gpu_d1_batch.sh (after export_ctheory_gpu_d1.py --tier minimal)"
exit 1
