#!/usr/bin/env bash
# One-shot setup + run for RCKangaroo or PSCKangaroo on a fresh cloud GPU box.
# Usage:
#   bash vultr/one_shot_gpu.sh <config.txt> [GPU=0] [SOLVER=psckangaroo] [RAMLIMIT=4]
#
# Environment:
#   SOLVER       psckangaroo (default) or rckangaroo
#   GPU          GPU index, e.g. 0 or 0123 (default 0)
#   RAMLIMIT     PSCKangaroo RAM limit in GB (default 4)
#   DP           Optional DP bits override
#   REPO         Path to distinguished-kangaroo checkout (auto-detected)
#   GPU_ARCH     e.g. "-gencode=arch=compute_89,code=sm_89" (auto-detected)
#
# Example:
#   SOLVER=psckangaroo GPU=0 RAMLIMIT=8 bash vultr/one_shot_gpu.sh \
#     output/forward/reduction_windows/block1/001_A_z_spm58b.txt
set -euo pipefail

CONFIG="${1:-}"
SOLVER="${SOLVER:-psckangaroo}"
GPU="${GPU:-0}"
RAMLIMIT="${RAMLIMIT:-4}"
DP="${DP:-0}"
# Detect repo/package root: if this script lives in vultr/, go up one level.
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
if [[ "$(basename "$SCRIPT_DIR")" == "vultr" ]]; then
  REPO="${REPO:-$(cd "$SCRIPT_DIR/.." && pwd)}"
else
  REPO="${REPO:-$SCRIPT_DIR}"
fi

if [[ -z "$CONFIG" || ! -f "$CONFIG" ]]; then
  echo "Usage: SOLVER=psckangaroo GPU=0 RAMLIMIT=4 bash $0 <config.txt>"
  echo "  <config.txt> is a 3-line kangaroo config: lo, hi, pubkey"
  exit 1
fi

log() { echo "[$(date +%H:%M:%S)] $*"; }
mkdir -p "$REPO/output"
SOLVED="${SOLVED:-$REPO/output/SOLVED.txt}"

log "=== One-shot GPU hunt: solver=$SOLVER gpu=$GPU config=$CONFIG ==="

# ---------------------------------------------------------------------------
# 1. GPU check
# ---------------------------------------------------------------------------
if ! command -v nvidia-smi &>/dev/null; then
  echo "ERROR: nvidia-smi not found. Use a cloud image with NVIDIA drivers + CUDA."
  echo "  Vultr/RunPod/Lambda: choose an Ubuntu + NVIDIA/CUDA template."
  exit 1
fi
nvidia-smi --query-gpu=index,name,memory.total --format=csv,noheader

# ---------------------------------------------------------------------------
# 2. System dependencies
# ---------------------------------------------------------------------------
export DEBIAN_FRONTEND=noninteractive
log "Installing system packages..."
apt-get update -qq
apt-get install -y -qq git build-essential wget python3-pip python3-venv

# ---------------------------------------------------------------------------
# 3. Python venv + Python deps
# ---------------------------------------------------------------------------
VENV_DIR="$REPO/.venv"
if [[ ! -d "$VENV_DIR/bin" ]]; then
  log "Creating Python venv at $VENV_DIR..."
  python3 -m venv "$VENV_DIR"
fi
log "Installing Python runtime deps..."
"$VENV_DIR/bin/python" -m pip install -q --upgrade pip
"$VENV_DIR/bin/python" -m pip install -q -r "$REPO/vultr/requirements-gpu.txt"

# ---------------------------------------------------------------------------
# 4. Build the selected solver
# ---------------------------------------------------------------------------
export PATH="$REPO/bin:${PATH:-}"
if ! command -v "$SOLVER" &>/dev/null; then
  log "Building $SOLVER..."
  case "$SOLVER" in
    psckangaroo)
      PSC_DIR="${PSC_DIR:-$REPO/vendor/PSCKangaroo}" \
        bash "$REPO/scripts/setup_psckangaroo_local.sh"
      ;;
    rckangaroo)
      RC_DIR="${RC_DIR:-$REPO/vendor/RCKangaroo}" \
        bash "$REPO/scripts/setup_rckangaroo_local.sh"
      ;;
    *)
      echo "ERROR: unknown solver '$SOLVER'. Use psckangaroo or rckangaroo."
      exit 1
      ;;
  esac
fi

# Determine the working directory for the solver (where RESULTS.TXT lands)
case "$SOLVER" in
  psckangaroo) SOLVER_DIR="${SOLVER_DIR:-$REPO/vendor/PSCKangaroo}" ;;
  *)           SOLVER_DIR="${SOLVER_DIR:-$REPO/vendor/RCKangaroo}" ;;
esac
mkdir -p "$SOLVER_DIR"

# ---------------------------------------------------------------------------
# 5. Build command and run
# ---------------------------------------------------------------------------
CMD_ARGS=("--solver" "$SOLVER" "--gpu" "$GPU")
if [[ "$DP" -gt 0 ]]; then
  CMD_ARGS+=("--dp" "$DP")
fi
if [[ "$SOLVER" == "psckangaroo" ]]; then
  CMD_ARGS+=("--ramlimit" "$RAMLIMIT")
fi

cmd=$("$REPO/.venv/bin/python" "$REPO/vultr/rckangaroo_cmd.py" "$CONFIG" "${CMD_ARGS[@]}")
log "CMD: $cmd"

rm -f "$SOLVER_DIR/RESULTS.TXT" "$REPO/RESULTS.TXT"
(cd "$SOLVER_DIR" && eval "$cmd")

# ---------------------------------------------------------------------------
# 6. Recover / verify a hit
# ---------------------------------------------------------------------------
found=0
for rf in "$SOLVER_DIR/RESULTS.TXT" "$REPO/RESULTS.TXT" "/root/PSCKangaroo/RESULTS.TXT" "/root/RCKangaroo/RESULTS.TXT"; do
  if [[ -f "$rf" ]]; then
    found=1
    log "RESULTS file found: $rf"
    # Try D1 -> k135 recovery first (Puzzle #135 phase paths)
    if "$REPO/.venv/bin/python" "$REPO/scripts/recover_k135_from_d1.py" -f "$rf" -o "$SOLVED"; then
      "$REPO/.venv/bin/python" "$REPO/vultr/verify_solution.py" "$SOLVED"
      exit 0
    fi
    # Otherwise, treat any full private key in RESULTS.TXT as the solution
    cp "$rf" "$SOLVED"
    log "Saved raw results to $SOLVED"
    exit 0
  fi
done

if [[ "$found" -eq 0 ]]; then
  log "No RESULTS.TXT produced. Solver may have failed or not found a hit."
  exit 1
fi
