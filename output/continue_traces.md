# Continue traces — gap fill report

## Summary
- Backward funding hops from sender: **10**
- Cluster ↔ donation sender overlap: **0**
- Puzzle #110 spends: **8**
- Puzzle #110 DER-r hits: **0**
- Good luck dust outputs: **4**
- DP tame/wild collisions: **0**

## Backward funding (who funded relay sender?)
- depth 0: `1EdsfeWN415scmdvRPQ4pBLwHxp61AC91k` → `1A9pDbsousBMqAENF2jGL3rQZHJsPMuP1K` (block 603346, tx `71b18c78b747e975…`)
- depth 1: `3EEJFjZURxShNr2AoJtbfcvCB749yzP7LP` → `1EdsfeWN415scmdvRPQ4pBLwHxp61AC91k` (block 602793, tx `22ff6e1b1a0292a5…`)
- depth 2: `3C9sekqCWMJRi9uhJpZ1Pz8irhAmvqoGxj` → `3EEJFjZURxShNr2AoJtbfcvCB749yzP7LP` (block 923939, tx `3b7c10c44ff74aef…`)
- depth 3: `bc1q2r9q3t827cs3y6qy7x8c27s5fqcaqwgzvz024j` → `3C9sekqCWMJRi9uhJpZ1Pz8irhAmvqoGxj` (block 910055, tx `50afc8cf9e6b1db8…`)
- depth 4: `bc1qujuxpf8umpkqeuxe2rmgjhtkeafq2nwj3wudv6` → `bc1q2r9q3t827cs3y6qy7x8c27s5fqcaqwgzvz024j` (block 909899, tx `c0b0879b198748df…`)
- depth 5: `bc1qhzf9kwxn5arvcdsua9pddc09cfc28q3ksxkgqc` → `bc1qujuxpf8umpkqeuxe2rmgjhtkeafq2nwj3wudv6` (block 909717, tx `9940198691f7777a…`)
- depth 6: `bc1q54wjphh23cya2dnyd4mc60ksamscx205vswj2a` → `bc1qhzf9kwxn5arvcdsua9pddc09cfc28q3ksxkgqc` (block 909281, tx `ef99d14d10353903…`)
- depth 7: `bc1q3kkvplm9grkqp0gxvww72zv8fgja6lnz7a54hk` → `bc1q54wjphh23cya2dnyd4mc60ksamscx205vswj2a` (block 909020, tx `a2563f67bf610361…`)
- depth 8: `bc1q2q9gs8ns0k4tn0eg282hlywzw07kkqc8evmz72` → `bc1q3kkvplm9grkqp0gxvww72zv8fgja6lnz7a54hk` (block 908865, tx `1a620f1a92feceaa…`)
- depth 9: `bc1qk5c8g2q7egax6auhsectg0fncynth5y2pkvrpe` → `bc1q2q9gs8ns0k4tn0eg282hlywzw07kkqc8evmz72` (block 908774, tx `24e1ac30efa0a310…`)

## Puzzle #110 full scan
- Txs: 11, spends: 8
- OP_RETURN block 603355: `<<< Good luck to everybody reading this >>>`
- OP_RETURN block 603346: `Public key as private key trace [X]`
- OP_RETURN block 601716: `Use btckeygen.com for key visualization!`

## Good luck tx (bookend)
- tx `b0a92ea5ae2a58bdf7c6252edc10e6a5a0f1cc4a05455792e4984ca84d2607f4` block 603355
  - OP_RETURN: <<< Good luck to everybody reading this >>>
  - puzzle #110: 12JzYkkN76xkwvcPT6AWKZtGX6w2LAgsJg (1636 sats)
  - 1HL7bAs1oto8DyZE1eCVtgPQN5xoF6tPMt: 999 sats
  - 1GbU7mQ6HXnRkVsRbNfG9fYNwtATZYsaTS: 999 sats
  - 1P4ym7CD8aixdtMpSFTY7w5QhFJdG7Ceki: 999 sats

## btckeygen.com tx (pre-relay, block 601716)
- tx `ed53ace1d284e1b9c5b2058fd296ee7d5be43efd6ce87d0a03adfe039c171e28` block 601716
  - OP_RETURN: Use btckeygen.com for key visualization!
  - puzzle #110: 12JzYkkN76xkwvcPT6AWKZtGX6w2LAgsJg (700 sats)
  - puzzle #64: 16jY7qLJnxb7CHZyqBP8qca9d51gAjyXQN (564 sats)
  - puzzle #50: 1MEzite4ReNuWaL5Ds17ePKt2dCxWEofwk (546 sats)
- funder depth 0: `14Geck9nE74mCxTKFQN7NQbL3ZhEuVd2iM` → `1LrfN8xWVC56fpvtwtTFzvKp8wcS7fY2LZ` block 601711
- funder depth 1: `199dHeuAuKbe3pYFeBgU7us7c5aEsrhNMo` → `14Geck9nE74mCxTKFQN7NQbL3ZhEuVd2iM` block 590421
- funder depth 2: `1879AJLeGytA3D2zP9ER5VXsio7MNBAG92` → `199dHeuAuKbe3pYFeBgU7us7c5aEsrhNMo` block 590421
- funder depth 3: `1GTc8wraoof4kMNRo1cQAEmQ2d9MoDQwX5` → `1879AJLeGytA3D2zP9ER5VXsio7MNBAG92` block 590421
- funder depth 4: `3P7iVby9ZKobXHH7jQARTaLQnYrMPHUGVL` → `1GTc8wraoof4kMNRo1cQAEmQ2d9MoDQwX5` block 590385
- funder depth 5: `3EEJFjZURxShNr2AoJtbfcvCB749yzP7LP` → `3P7iVby9ZKobXHH7jQARTaLQnYrMPHUGVL` block 614834
- `1HL7bAs1oto8DyZE1eCVtgPQN5xoF6tPMt`: 5 txs, spends 3, r-hits 0
- `1GbU7mQ6HXnRkVsRbNfG9fYNwtATZYsaTS`: 5 txs, spends 3, r-hits 0
- `1P4ym7CD8aixdtMpSFTY7w5QhFJdG7Ceki`: 5 txs, spends 3, r-hits 0

## DP collisions
- 11 DPs, 0 tame/wild x-collisions

## What's still missing
- **GPU kangaroo** on trailing-66 window for R, P, or puzzle #135 pubkey
- **No second ECDSA signature** with same r — nonce-reuse ruled out
- Relay cluster has **no** on-chain hex for trailing_138 or signer x
- Donation senders (ordinals JPEG etc.) unrelated to relay cluster
- If overlap=0: relay path and donation path are separate on-chain stories