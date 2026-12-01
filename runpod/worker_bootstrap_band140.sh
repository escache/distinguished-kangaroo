#!/usr/bin/env bash
# Remote worker bootstrap for the #140 CPU band-D1 batch-2 hunt (RTX 4090 pod).
# Launches one bsgs-band process per line of /workspace/band/shards.env
# (each line: "START COUNT OUTSUFFIX"), nohup'd, logging to /workspace/band/logs/.
#
# The orchestrator (deploy_band_d1_batch2.sh) precomputes the disjoint
# (start, count) slice of the 2688-slot blind-priority list for every vCPU
# of every pod; this script is deliberately dumb.
#
# Env overrides: TOP_R2 (default 96), D2_MODE (default gap5est+ratios), CENTER.
set -euo pipefail

BAND=/workspace/band
REPO="${REPO:-/workspace/band/repo}"
TOP_R2="${TOP_R2:-96}"
D2_MODE="${D2_MODE:-gap5est+ratios}"
CENTER="${CENTER:-0.97}"

mkdir -p "$BAND/logs"
pkill -f 'research/ctheory/cpu_band_d1_hunt.py' 2>/dev/null || true
: > "$BAND/bootstrap.log"
: > "$BAND/pids"

n=0
while read -r start count suf; do
  [[ -z "${start:-}" || "${suf:-#}" == "#" || -z "${count:-}" ]] && continue
  echo "[$(date +%H:%M:%S)] launch $suf start=$start count=$count" >> "$BAND/bootstrap.log"
  (
    cd "$REPO"
    PYTHONPATH=. PYTHONUNBUFFERED=1 nohup python3 research/ctheory/cpu_band_d1_hunt.py \
      --run --top-r2 "$TOP_R2" --d2 "$D2_MODE" --center "$CENTER" \
      --start "$start" --count "$count" --out "$suf" \
      >> "$BAND/logs${suf}.out" 2>&1 &
    echo $! >> "$BAND/pids"
  )
  n=$((n + 1))
done < "$BAND/shards.env"

echo "[$(date +%H:%M:%S)] $n shard processes launched" >> "$BAND/bootstrap.log"
