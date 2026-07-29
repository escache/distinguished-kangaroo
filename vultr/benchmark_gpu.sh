#!/usr/bin/env bash
# Measure real solver throughput on this box, then project #135 tier ETAs.
#
#   bash vultr/benchmark_gpu.sh                 # both solvers, 120 s each
#   BENCH_SECS=300 SOLVERS=rckangaroo bash vultr/benchmark_gpu.sh
#   BENCH_RANGE=76 GPU=0 bash vultr/benchmark_gpu.sh
#
# RCKangaroo runs in its own benchmark mode (no -pubkey). PSCKangaroo has none
# ("Benchmark mode not supported in TRAP/HUNT version"), so it gets a freshly
# generated key in the same bit range and is stopped on the timer.
set -euo pipefail

REPO="${REPO:-$(cd "$(dirname "$0")/.." && pwd)}"
cd "$REPO"

BENCH_SECS="${BENCH_SECS:-120}"
BENCH_RANGE="${BENCH_RANGE:-76}"
BENCH_DP="${BENCH_DP:-16}"
SOLVERS="${SOLVERS:-rckangaroo psckangaroo}"
GPU="${GPU:-}"
OUT_DIR="${OUT_DIR:-$REPO/output/bench}"
PYTHON="${PYTHON:-python3}"

mkdir -p "$OUT_DIR"
log() { echo "[$(date +%H:%M:%S)] $*"; }

if ! command -v nvidia-smi &>/dev/null; then
  echo "ERROR: nvidia-smi not found — this benchmark needs a CUDA GPU." >&2
  exit 1
fi
nvidia-smi --query-gpu=index,name,memory.total,driver_version --format=csv,noheader

export PATH="$REPO/bin:${PATH:-}"

build_solver() {
  local solver=$1
  command -v "$solver" &>/dev/null && return 0
  log "building $solver..."
  case "$solver" in
    psckangaroo) bash "$REPO/scripts/setup_psckangaroo_local.sh" ;;
    *) bash "$REPO/scripts/setup_rckangaroo_local.sh" ;;
  esac
}

# A random key in the benchmark range keeps PSCKangaroo honest: it solves a real
# target rather than replaying a cached one.
bench_target() {
  "$PYTHON" - "$BENCH_RANGE" <<'PY'
import secrets, sys
from coincurve import PrivateKey

bits = int(sys.argv[1])
k = (1 << (bits - 1)) | secrets.randbits(bits - 1)
print(f"{1 << (bits - 1):x}")
print(PrivateKey.from_int(k).public_key.format(compressed=True).hex())
PY
}

run_bench() {
  local solver=$1 logfile="$OUT_DIR/$1.log"
  local -a cmd=("$solver" -dp "$BENCH_DP" -range "$BENCH_RANGE")
  [[ -n "$GPU" ]] && cmd+=(-gpu "$GPU")

  if [[ "$solver" == "psckangaroo" ]]; then
    local start pubkey
    { read -r start; read -r pubkey; } < <(bench_target)
    cmd+=(-start "$start" -pubkey "$pubkey" -ramlimit "${RAMLIMIT:-8}" -concurrent 1)
  fi

  log "running: ${cmd[*]} (${BENCH_SECS}s)"
  # stdbuf: both solvers printf their speed lines without flushing, so piping to
  # tee buffers them into a 4 KB block and a killed run leaves an empty log.
  # SIGINT lets the solvers flush their final speed line; the timer expiring is
  # the expected exit path, so a non-zero status here is not a failure.
  stdbuf -oL -eL timeout -s INT "$BENCH_SECS" "${cmd[@]}" 2>&1 | tee "$logfile" || true

  if ! grep -q "Speed:" "$logfile"; then
    log "WARNING: no speed lines from $solver — see $logfile"
    return 1
  fi
}

logs=()
for solver in $SOLVERS; do
  if ! build_solver "$solver"; then
    log "WARNING: $solver build failed, skipping"
    continue
  fi
  if run_bench "$solver"; then
    logs+=("$OUT_DIR/$solver.log")
  fi
done

if [[ ${#logs[@]} -eq 0 ]]; then
  echo "ERROR: no solver produced a usable benchmark log." >&2
  exit 1
fi

log "=== results ==="
"$PYTHON" "$REPO/vultr/gpu_benchmark.py" "${logs[@]}"
