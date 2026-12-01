# Puzzle #71 versus #140: prediction status

Both targets remain unsolved in the local `data/puzzle_targets.csv`. The comparison below uses exact interval endpoints and `decompose_extended`; no unknown scalar is inferred.

| Target | Range size | Public key | Exact index-forced coordinates | Remaining task |
|---|---:|---|---|---|
| #71 | `2^70` keys | Not recorded; address only | `S3=6`, `gamma3=0`, `S4=1`, `gamma4=5`, `S5..S9=1`; `R2` can be 219–237 | Verify private-key candidates against the address; no applicable target-point kangaroo without a public key |
| #140 | `2^139` keys | Recorded compressed point `031f6a332d3c5c4f2de2378c012f429cd109ba07d69690c6c701b6bb87860d6640` | `S3=35` or `36`, `S4=3`, `S5..S9=1`, `gamma5=2`; `R2` can be 44590–48160 | Interval discrete log against the public point, requiring work on the order of `2^69.5` group operations without a validated prior |

For #140, the recorded compressed public key hashes to `ffbb35a7bb9bbe16c1aa2534f7ff11d59c8e3d1a`, exactly the dataset's target HASH160. This validates the local target-point pairing, not a private-key prediction.

The forced cubic coordinates are consequences of the full advertised ranges. They do not remove unknown keys. The index-only offset model tested on seven held-out solved tiers performed worse than the interval midpoint (`output/index_prediction_status_20261019.md`). The earlier C-Theory focus-slot search also has no validated target coverage: the later structural audit (`papers/bitcoin_puzzle_structural_audit_20261008.md`) reports 0 of 7 held-out solved keys in 96 exported D1 intervals, with only `1.634 × 10^-12` of #140's scalar interval covered under a uniform baseline. Therefore neither the index model nor those slots justify excluding the rest of #140.

**Recommendation.** Use #140 for any next *target-specific* test that requires public-point verification. Use #71 for generator-model tests or address checks, where its smaller interval helps, but do not treat its fixed coefficients as a predicted key. A prospective #140 search needs a prevalidated prior or a feasible compute budget; the current research supplies neither.

Reproduce local facts:

```sh
python3 - <<'PY'
import hashlib
from kangaroo_solver.ctheory import decompose_extended
from kangaroo_solver.puzzle_db import get_puzzle
for n in (71, 140):
    p = get_puzzle(n)
    lo, hi = decompose_extended(p.range_min), decompose_extended(p.range_max)
    print(n, p.range_max-p.range_min+1, bool(p.public_key), lo['s3'], hi['s3'], lo['r2'], hi['r2'])
    if p.public_key:
        print(hashlib.new('ripemd160', hashlib.sha256(bytes.fromhex(p.public_key)).digest()).hexdigest() == p.hash160)
PY
```
