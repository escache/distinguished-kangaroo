# Bitcoin puzzle feasibility revalidation — 2026-09-18

## Result

No unknown Bitcoin Puzzle private key was recovered.  The supplied local corpus
contains no validated entropy-reducing relation or missing key material that
turns an unknown target into a feasible recovery problem.

## Fresh read-only integrity check

Executed from the repository root:

```sh
env PYTHONDONTWRITEBYTECODE=1 python3 -c "... load_puzzles(); verify every recorded solved private key against its recorded public key ..."
```

The calculation used `kangaroo_solver.puzzle_db.load_puzzles` and the local,
pure-Python `kangaroo_solver.secp256k1.verify_private_key` implementation.  It
reported:

| Check | Result |
|---|---:|
| Puzzle rows | 160 |
| Solved rows | 83 |
| Unknown rows | 77 |
| Recorded solved keys matching recorded public keys | 83/83 |
| Invalid advertised interval widths | 0 |
| Unknown targets with an exposed public key | #140, #145, #150, #155, #160 |
| Unknown address-only targets | 72 |

The first unknown target remains #71.  Its interval has exactly
`2^70 = 1180591620717411303424` candidates and the local dataset has no public
key for it.  Consequently a kangaroo/BSGS ECDLP run cannot be formed from the
available data; only an address-hash preimage search would apply.

## Reconciled evidence

- `output/non_bruteforce_audit_20260831.md` records falsification of the
  creator-pattern, BIP32/seed, metadata/DP, affine/hash, and candidate-anchor
  theories against known ground truth.
- `output/narrowing_audit_20260908.md` shows the apparent R2 effect is broadly
  consistent with the scalar mass already covered and that the 96 exported D1
  intervals contained 0 of 7 applicable known keys.  It is not a validated
  narrowing rule for an unsolved target.
- `output/try_all_puzzles_report.json` reports zero matches from the recorded
  DP material across all 160 targets.

## Scope and non-claims

This is a local-data integrity and feasibility conclusion, not a proof that no
future public clue, creator disclosure, spend transaction, implementation
failure, or quantum capability could change the situation.  It does not claim
current blockchain balances or puzzle status.  It also does not treat a
bounded computation or a fitted model as a private-key recovery method.
