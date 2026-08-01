# Recoverable Bitcoin scan

Focus: **cryptographic recovery** and **feasible kangaroo**, not Aranyn-specific paths.

## Summary

| Metric | Value |
|--------|------:|
| Signatures analyzed | 115 |
| ECDSA critical (reuse/recovered) | 0 |
| ECDSA investigate (lattice candidates) | 0 |
| Puzzle kangaroo targets (≤160 bit, unsolved) | 6 |
| Unspent 50 BTC coinbases (blocks 1–500) | 471 (~23550 BTC) |

## ECDSA weakness scan

**No nonce reuse or recovered keys** in harvested early-coinbase signatures.
Early miner keys used proper full-width nonces in all samples checked.

## Puzzle challenge targets (GPU kangaroo)

| Bits | BTC | Address | Method |
|-----:|----:|---------|--------|
| 135 | 13.5 | `16RGFo6hjq9ym6Pj7N5H7L1NR1rVPJyw2v` | kangaroo ~2^68 |
| 140 | 14.0 | `1QKBaU6WAeycb3DbKbLBkX7vJiaS8r42Xo` | kangaroo ~2^70 |
| 145 | 14.5 | `19GpszRNUej5yYqxXoLnbZWKew3KdVLkXg` | kangaroo ~2^72 |
| 150 | 15.0 | `1MUJSJYtGPVGkBCTqGspnxyHahpt5Te8jy` | kangaroo ~2^75 |
| 155 | 15.5 | `1AoeP37TmHdFh8uN72fu9AqgtLrUwcv2wJ` | kangaroo ~2^78 |
| 160 | 16.0 | `1NBC8uXJy1GiJ6drkiZa1WuKn51ps7EPTv` | kangaroo ~2^80 |

## Unspent early 50 BTC coinbases

**471** coinbases from blocks 1–500 remain unspent (~**23550 BTC**).
Recovery requires **ECDLP** (Pollard kangaroo ~2^128 per key), not a signature flaw.
Block 1 is among these; any unspent P2PK coinbase is equally hard without range metadata.

## Recovery priority

1. **Nonce reuse** (if found) — instant, full balance
2. **Puzzle #71–#160** — bounded kangaroo, known pubkeys, public challenge
3. **Lattice** — only if ≥8 sigs + proven nonce bias (none confirmed here)
4. **Unspent coinbases** — full 256-bit ECDLP unless key range narrows
