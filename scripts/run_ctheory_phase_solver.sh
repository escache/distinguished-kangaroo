#!/usr/bin/env bash
# =============================================================================
# CTheory / Phase Solver — complete verbose pipeline
#
# Runs the full Bitcoin ECDLP solve workflow end-to-end:
#   1. Reduction plan
#   2. Collision theory merge (parse DPs → classify → detect collisions)
#   3. Two-phase CPU kangaroo (tame → wild)
#   4. Split-phase export (tame table for multi-GPU)
#   5. GPU / RunPod manifest export
#
# Usage:
#   ./scripts/run_ctheory_phase_solver.sh
#   TARGET=block1   ./scripts/run_ctheory_phase_solver.sh
#   TARGET=puzzle135 GPU=RTX4090 WILD_STEPS=5000000 ./scripts/run_ctheory_phase_solver.sh
#
# Targets: block1 | puzzle71 | puzzle135 | signer
# =============================================================================

set -euo pipefail

# ── Configuration (override via environment) ────────────────────────────────
TARGET="${TARGET:-block1}"              # block1 | puzzle71 | puzzle135 | signer
GPU="${GPU:-RTX4090}"                   # RTX4090 | MI300X | A100
INPUT="${INPUT:-solver_data/original_binary_input.txt}"
OUT="${OUT:-output/ctheory_run}"
TRAILING_BITS="${TRAILING_BITS:-66}"
KANGAROOS="${KANGAROOS:-8}"
TAME_STEPS="${TAME_STEPS:-}"            # empty = auto
WILD_STEPS="${WILD_STEPS:-10000000}"
SEED="${SEED:-0}"
SKIP_CPU_SOLVE="${SKIP_CPU_SOLVE:-0}"   # 1 = skip slow CPU kangaroo
SKIP_TAME_EXPORT="${SKIP_TAME_EXPORT:-0}" # 1 = skip tame table export

# ── Resolve repo root ─────────────────────────────────────────────────────────
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

SOLVER=(python3 ctheory_phase_solver.py)
TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
LOG="$OUT/run_${TIMESTAMP}.log"
RUN_DIR="$OUT/${TARGET}_${TIMESTAMP}"

mkdir -p "$OUT" "$RUN_DIR"

# ── Logging helpers ───────────────────────────────────────────────────────────
log()  { echo "[$(date -u +%H:%M:%S)] $*" | tee -a "$LOG"; }
step() { echo "" | tee -a "$LOG"; log "══════════════════════════════════════════════════════════════"; log "STEP $1: $2"; log "══════════════════════════════════════════════════════════════"; }
die()  { log "ERROR: $*"; exit 1; }

target_args() {
  case "$TARGET" in
    block1)    echo --block1 --trailing-range --trailing-bits "$TRAILING_BITS" ;;
    puzzle71)  echo --puzzle 71 --trailing-range --trailing-bits "$TRAILING_BITS" ;;
    puzzle135) echo --puzzle 135 --trailing-range --trailing-bits "$TRAILING_BITS" ;;
    signer)    echo --signer --trailing-range --trailing-bits "$TRAILING_BITS" ;;
    *) die "Unknown TARGET='$TARGET'. Use: block1 | puzzle71 | puzzle135 | signer" ;;
  esac
}

TARGET_FLAGS=($(target_args))

# ── Banner ────────────────────────────────────────────────────────────────────
step 0 "CTheory / Phase Solver — full pipeline"
log "Repository : $ROOT"
log "Target     : $TARGET"
log "GPU export : $GPU"
log "Input DPs  : $INPUT"
log "Output dir : $RUN_DIR"
log "Log file   : $LOG"
log "Trailing   : ${TRAILING_BITS}-bit window"
log "Kangaroos  : $KANGAROOS"
log "Wild steps : $WILD_STEPS"
log "Seed       : $SEED"
log ""
log "Pipeline stages:"
log "  [1] plan          — rank reduction windows"
log "  [2] merge         — collision theory (tame/wild classify + collide)"
log "  [3] solve         — two-phase CPU kangaroo (tame → wild)"
log "  [4] tame export   — tame DP table for split-GPU runs"
log "  [5] export-runpod — GPU kangaroo config + RunPod manifest"
log ""

[[ -f "$INPUT" ]] || die "Input file not found: $INPUT"
[[ -f ctheory_phase_solver.py ]] || die "Run from repo root (ctheory_phase_solver.py missing)"

# ── Step 1: Reduction plan ──────────────────────────────────────────────────
step 1 "Reduction plan — rank search windows and techniques"
log "Command: ${SOLVER[*]} plan"
if ! "${SOLVER[@]}" plan 2>&1 | tee -a "$LOG" "$RUN_DIR/01_plan.txt"; then
  die "plan failed"
fi
log "Saved: $RUN_DIR/01_plan.txt"

# ── Step 2: Collision theory merge ───────────────────────────────────────────
step 2 "CTheory merge — parse DPs, classify tame/wild, detect collisions"
log "Command: ${SOLVER[*]} merge $INPUT ${TARGET_FLAGS[*]} -o $RUN_DIR"
log ""
log "Collision theory:"
log "  • Parse distinguished points from binary dump"
log "  • Classify each DP as tame (k1+d)·G or wild Q+d·G"
log "  • Detect same-x collisions between herds"
log "  • Recover k = k1 + tame_dist - wild_dist (mod n)"
log ""

MERGE_RC=0
"${SOLVER[@]}" merge "$INPUT" "${TARGET_FLAGS[@]}" -o "$RUN_DIR" 2>&1 | tee -a "$LOG" "$RUN_DIR/02_merge.txt" || MERGE_RC=$?

if [[ $MERGE_RC -eq 0 ]]; then
  log ""
  log "*** SOLVED via collision theory merge ***"
  log "Check: $RUN_DIR/solution_*.txt"
  log "Full log: $LOG"
  exit 0
fi
log "Merge: no verified collision (expected — GPU workfiles usually needed)"
log "Saved: $RUN_DIR/02_merge.txt"

# ── Step 3: Two-phase CPU kangaroo ────────────────────────────────────────────
if [[ "$SKIP_CPU_SOLVE" == "1" ]]; then
  step 3 "SKIP — CPU two-phase kangaroo (SKIP_CPU_SOLVE=1)"
else
  step 3 "Two-phase CPU kangaroo — tame phase then wild phase"
  log "Command: ${SOLVER[@]} solve ${TARGET_FLAGS[*]} -o $RUN_DIR/solution.txt \\"
  log "           --kangaroos $KANGAROOS --wild-steps $WILD_STEPS --seed $SEED"
  log ""
  log "Phase 1 (tame): build distinguished-point table over search range"
  log "Phase 2 (wild): walk from target pubkey Q, collide against tame table"
  log ""

  SOLVE_ARGS=(
    solve "${TARGET_FLAGS[@]}"
    -o "$RUN_DIR/solution.txt"
    --kangaroos "$KANGAROOS"
    --wild-steps "$WILD_STEPS"
    --seed "$SEED"
  )
  [[ -n "$TAME_STEPS" ]] && SOLVE_ARGS+=(--tame-steps "$TAME_STEPS")

  SOLVE_RC=0
  "${SOLVER[@]}" "${SOLVE_ARGS[@]}" 2>&1 | tee -a "$LOG" "$RUN_DIR/03_solve.txt" || SOLVE_RC=$?

  if [[ $SOLVE_RC -eq 0 ]]; then
    log ""
    log "*** SOLVED via two-phase kangaroo ***"
    log "Solution: $RUN_DIR/solution.txt"
    cat "$RUN_DIR/solution.txt" | tee -a "$LOG"
    log "Full log: $LOG"
    exit 0
  fi
  log "CPU solve: no key in budget (expected for large ranges)"
  log "Saved: $RUN_DIR/03_solve.txt"
fi

# ── Step 4: Tame phase export (split-GPU) ─────────────────────────────────────
if [[ "$SKIP_TAME_EXPORT" == "1" ]]; then
  step 4 "SKIP — tame table export (SKIP_TAME_EXPORT=1)"
else
  step 4 "Tame phase export — DP table for wild phase on second GPU"
  TAME_OUT="$RUN_DIR/tame_table.json"
  log "Command: ${SOLVER[@]} tame ${TARGET_FLAGS[*]} -o $TAME_OUT \\"
  log "           --kangaroos $KANGAROOS --seed $SEED"
  log ""
  log "Export tame table → run wild phase on another GPU:"
  log "  python3 ctheory_phase_solver.py wild ${TARGET_FLAGS[*]} --tame $TAME_OUT"
  log ""

  TAME_ARGS=(
    tame "${TARGET_FLAGS[@]}"
    -o "$TAME_OUT"
    --kangaroos "$KANGAROOS"
    --seed "$SEED"
  )
  [[ -n "$TAME_STEPS" ]] && TAME_ARGS+=(--tame-steps "$TAME_STEPS")

  "${SOLVER[@]}" "${TAME_ARGS[@]}" 2>&1 | tee -a "$LOG" "$RUN_DIR/04_tame.txt"
  log "Saved: $TAME_OUT"
  log "Saved: $RUN_DIR/04_tame.txt"

  # Optional quick wild pass against exported tame table
  step "4b" "Wild phase against exported tame table"
  log "Command: ${SOLVER[@]} wild ${TARGET_FLAGS[*]} --tame $TAME_OUT \\"
  log "           --wild-steps $WILD_STEPS --seed $((SEED + 1)) -o $RUN_DIR/solution_wild.txt"

  WILD_RC=0
  "${SOLVER[@]}" wild "${TARGET_FLAGS[@]}" \
    --tame "$TAME_OUT" \
    --wild-steps "$WILD_STEPS" \
    --seed "$((SEED + 1))" \
    -o "$RUN_DIR/solution_wild.txt" \
    2>&1 | tee -a "$LOG" "$RUN_DIR/04b_wild.txt" || WILD_RC=$?

  if [[ $WILD_RC -eq 0 ]]; then
    log ""
    log "*** SOLVED via split-phase tame/wild ***"
    cat "$RUN_DIR/solution_wild.txt" | tee -a "$LOG"
    log "Full log: $LOG"
    exit 0
  fi
  log "Split-phase wild: no collision in budget"
fi

# ── Step 5: GPU / RunPod export ───────────────────────────────────────────────
step 5 "GPU export — kangaroo config + RunPod pod manifest"
log "Command: ${SOLVER[@]} export-runpod ${TARGET_FLAGS[*]} --gpu $GPU -o $RUN_DIR"
log ""

EXPORT_ARGS=(export-runpod "${TARGET_FLAGS[@]}" --gpu "$GPU" -o "$RUN_DIR")
"${SOLVER[@]}" "${EXPORT_ARGS[@]}" 2>&1 | tee -a "$LOG" "$RUN_DIR/05_export_runpod.txt"

# Locate generated manifest
MANIFEST="$(find "$RUN_DIR" -maxdepth 1 -name '*_runpod.json' | head -1)"
KANGAROO="$(find "$RUN_DIR" -maxdepth 1 -name '*_kangaroo.txt' | head -1)"

log ""
log "GPU artifacts:"
[[ -n "$KANGAROO" ]] && log "  Kangaroo config : $KANGAROO"
[[ -n "$MANIFEST" ]]  && log "  RunPod manifest : $MANIFEST"

if [[ -n "$MANIFEST" ]]; then
  log ""
  log "RunPod pod template overrides (from manifest):"
  python3 - <<'PY' "$MANIFEST" 2>&1 | tee -a "$LOG"
import json, sys
m = json.load(open(sys.argv[1]))
rp = m.get("runpod", {})
for k, v in rp.items():
    print(f"  {k}: {v}")
print(f"\n  kangaroo_config: {m.get('kangaroo_config')}")
print(f"  solver:          {m.get('solver_recommendation')}")
PY
fi

# ── Step 6: Legacy solve.py cross-check ───────────────────────────────────────
step 6 "Legacy pipeline cross-check (solve.py block1 classify)"
if [[ "$TARGET" == "block1" && -f solve.py ]]; then
  log "Command: python3 solve.py classify $INPUT --block1 --trailing-range --trailing-bits $TRAILING_BITS"
  python3 solve.py classify "$INPUT" --block1 --trailing-range --trailing-bits "$TRAILING_BITS" \
    2>&1 | tee -a "$LOG" "$RUN_DIR/06_legacy_classify.txt" || true
  log "Saved: $RUN_DIR/06_legacy_classify.txt"
else
  log "Skipped (target=$TARGET or solve.py missing)"
fi

# ── Summary ───────────────────────────────────────────────────────────────────
step DONE "Pipeline complete — no key recovered in CPU budget"
log ""
log "Results directory: $RUN_DIR"
log "Full verbose log : $LOG"
log ""
log "Files produced:"
find "$RUN_DIR" -type f | sort | while read -r f; do
  log "  $f"
done
log ""
log "────────────────────────────────────────────────────────────────"
log "NEXT STEPS (GPU)"
log "────────────────────────────────────────────────────────────────"
if [[ -n "$KANGAROO" ]]; then
  log "1. Deploy RunPod pod using manifest: $MANIFEST"
  log "2. Upload kangaroo config: $KANGAROO"
  log "3. Run GPU solver (NVIDIA example):"
  log "     ./rckangaroo -range \$(head -1 $KANGAROO) \$(sed -n '2p' $KANGAROO) -pub \$(tail -1 $KANGAROO)"
  log "4. Merge GPU tame + wild workfiles:"
  log "     python3 ctheory_phase_solver.py merge $INPUT ${TARGET_FLAGS[*]} -o $RUN_DIR"
fi
log ""
log "Re-run with different target:"
log "  TARGET=puzzle135 GPU=MI300X ./scripts/run_ctheory_phase_solver.sh"
log "  TARGET=block1 WILD_STEPS=50000000 ./scripts/run_ctheory_phase_solver.sh"
log "  SKIP_CPU_SOLVE=1 ./scripts/run_ctheory_phase_solver.sh   # merge + export only"
log ""

exit 1
