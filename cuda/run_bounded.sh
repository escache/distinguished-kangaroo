#!/usr/bin/env bash
# Clock-seeded families whose keyspace is ~2^41 per calendar year: sweep the
# wallet era at full millisecond resolution instead of the whole space.
#
# 2011-01-01T00:00:00Z .. 2019-01-01T00:00:00Z = 252,460,800,000 milliseconds
# per family, ~38 min each on one RTX 5090.
set -u
cd "${1:-/root/we}"

BIN=./weak_entropy_cuda
START_MS=1293840000000   # 2011-01-01T00:00:00Z
COUNT_MS=252460800000    # through 2018-12-31T23:59:59.999Z

for family in java_util_random java_sha1prng sha256_unix_millis; do
  echo "== bounded $family $(date -u +%H:%M:%S)" >&2
  $BIN --family "$family" --start "$START_MS" --count "$COUNT_MS" --block 268435456 \
       --index loyce.idx --label "wallet-era-2011-2018-ms" --out hits.jsonl \
       >> results.jsonl 2>> sweep.log
done
echo "BOUNDED_DONE $(date -u +%H:%M:%S)" >&2
