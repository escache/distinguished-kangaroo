#!/usr/bin/env bash
# Detection check + exhaustive sweeps, in the order the keyspaces matter.
#
# Stage 1 replays seeds whose addresses were planted in a spiked copy of the
# index: 18 plants must come back, otherwise a zero-hit sweep proves nothing.
# Stage 2 is the real thing, against the untouched index.
#
# Usage: cuda/run_sweeps.sh /root/we   (expects weak_entropy_cuda, loyce.idx,
# spiked.idx in that directory; writes results.jsonl, hits.jsonl, sweep.log)
set -u
cd "${1:-/root/we}"

BIN=./weak_entropy_cuda
RESULTS=results.jsonl
HITS=hits.jsonl
: > "$RESULTS"
: > "$HITS"

spike() {  # family start count
  echo "== spike-check $1 start=$2 count=$3" >&2
  $BIN --family "$1" --start "$2" --count "$3" --index spiked.idx --label "spike-check" \
       --out "$HITS" >> "$RESULTS" 2>> sweep.log
}

sweep() {  # family start count [stride] [label]
  echo "== sweep $1 start=$2 count=$3 stride=${4:-1} $(date -u +%H:%M:%S)" >&2
  $BIN --family "$1" --start "$2" --count "$3" --stride "${4:-1}" --index loyce.idx \
       --label "${5:-exhaustive}" --out "$HITS" >> "$RESULTS" 2>> sweep.log
}

if [ "${STAGE:-all}" != "sweeps" ]; then
  spike php_mt_rand_legacy 0 1024
  spike phpcoinaddress_legacy 999424 1024
  spike glibc_rand 1300000000 1024
  spike dotnet_system_random 1689999360 1024
  spike minstd_rand0 12288 1024
  spike sha256_unix_seconds 1399999488 1024
  echo "spike hits: $(grep -c spike-check "$HITS" || true) (expect 18)" >&2
fi

if [ "${STAGE:-all}" != "spikes" ]; then
  sweep php_mt_rand_legacy    0 4294967296
  sweep phpcoinaddress_legacy 0 4294967296
  sweep glibc_rand            0 4294967296
  sweep minstd_rand0          0 2147483648
  sweep minstd_rand           0 2147483648
  sweep dotnet_system_random  0 4294967296
  sweep sha256_unix_seconds   0 2147483648
fi
echo "ALL_DONE $(date -u +%H:%M:%S)" >&2
