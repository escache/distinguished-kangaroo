# Non-brute-force audit — 2026-08-31

Scope: every method that could recover an unknown puzzle key (esp. #71) without
exponential search, tested against ground truth (address hash160s, verified keys,
public solve records).

## Verified ground truth

| Item | Value | Source |
|------|-------|--------|
| #135 key | `0x6d9392a16883f90903d5f78da57af07eb2` | repo CSV; verified: pubkey+hash160 match #135 address; matches privatekeys.pw solve record (RetiredCoder, 2026-07-28) |
| #71 | address-only, no pubkey ever revealed | repo; privatekeys.pw ("UNSOLVED", "Puzzle #71 keys directory" is generated noise) |
| Corpus | 83 solved keys (#1–#70, #75, #80, …, #135) | repo CSV == privatekeys.pw solved export (byte-identical) |

## Tests run today

1. **TRAILING_138 as key for #135** — falsified (`verify_private_key` False; pubkey
   `02790b0e…` ≠ `02145d26…`).
2. **DP binary as walk distances** — every metadata slice width (8–80 bits), first/last
   aligned, as kangaroo distance against: all 83 solved keys, tame starts `2^(n-1)`,
   TRAILING, DP-to-DP chains: 0 hits.
3. **DP x-coordinates as pubkeys** (both parities) — 0 matches against all 160 puzzle
   addresses.
4. **DP x = (start + d)·G consistency** for d in {1896581916, 1126844177, 783018631,
   434049137} with starts {k135, 2^134, −k135, TRAILING}, signs ±: 0 hits.
5. **k135 = 2^134 + t − w (collision formula)** over all recorded t,w: no solution.
6. **#71 candidates**: LOW71 anchor, T>>71, k135 low/high 71, DP distances,
   DP-x-as-pubkey: all hash160-mismatch. Repo's own orbit sweep (1,800 seeds):
   0 address hits.
7. **Transcripts (Google Takeout)**: 26 unique bitcoin addresses in 4,894 texts,
   0 match puzzle targets; no key fragments in puzzle threads.
8. **DP parse layout**: 11 valid secp256k1 x-coordinates confirmed; metadata gaps
   512/1024/256/138 bits; trailing 138 bits = 0x677c41c5… (135-bit, in #135 range,
   but NOT the #135 key).

## Conclusion

No non-brute-force method recovers any unknown puzzle key from available data.
Every structural hypothesis (creator protocol, set-bits, CLI fingerprint, sequence
tests, affine/hash relations, DP metadata decode, metadata anchors) is falsified
against the address hash160 or the verified #135 key.

Remaining legitimate paths are all search-class or blocked on missing public data:
- #71: blind 2^70 address scan (no pubkey → no kangaroo/BSGS).
- #140/#145/…/#160: kangaroo/BSGS on exposed pubkeys; #140 ≈ 2^70 group ops.
- Block 1 / #160: single-signature algebra closed; needs 2nd signature or proven
  bit-prefix.
