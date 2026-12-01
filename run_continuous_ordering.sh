#!/usr/bin/env bash

set -u

cd "$(dirname "$0")"
cycle=0
max_bits="${MAX_BITS:-256}"
max_trials="${MAX_TRIALS:-100}"
run_seconds="${RUN_SECONDS:-180}"
ramp_threshold="${RAMP_THRESHOLD:-1.0}"

while true; do
  echo "===== CONTINUOUS CYCLE $cycle ====="
  timeout --signal=INT --kill-after=10s "${run_seconds}s" \
    python3 -m shor_sim.cli run \
    --initial-bits=10 \
    --max-bits="$max_bits" \
    --max-gens=20 \
    --passes=8 \
    --suite-window=3 \
    --initial-trials=30 \
    --max-trials="$max_trials" \
    --ramp-time-threshold="$ramp_threshold" \
    --pure-order-finding \
    --seed="$cycle"
  cycle=$((cycle + 1))
done
