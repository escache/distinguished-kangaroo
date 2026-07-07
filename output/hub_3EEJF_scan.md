# Hub targeted scan — `3EEJFjZURxShNr2AoJtbfcvCB749yzP7LP`

## Hub profile
- **203,498** total txs — high-volume service wallet
- Funded: 147642.71 BTC received
- Full scan infeasible; this report covers **campaign-linked** txs only.

## Campaign tx analysis
### `22ff6e1b1a0292a5…` block 602793
- Hub role: **output**

### `4fddf23bfc81148b…` block 614834
- Hub role: **output**

### `71b18c78b747e975…` block 603346
- Hub role: **none**

### `ed53ace1d284e1b9…` block 601716
- Hub role: **none**
- OP_RETURN: `Use btckeygen.com for key visualization!`
- puzzle #110: `12JzYkkN76xkwvcPT6AWKZtGX6w2LAgsJg` (700 sats)
- puzzle #64: `16jY7qLJnxb7CHZyqBP8qca9d51gAjyXQN` (564 sats)
- puzzle #50: `1MEzite4ReNuWaL5Ds17ePKt2dCxWEofwk` (546 sats)
- hits: [{'type': 'watch', 'label': 'puzzle_110'}, {'type': 'puzzle', 'bits': 50}, {'type': 'puzzle', 'bits': 64}, {'type': 'puzzle', 'bits': 110}]

### `03217c5fa3ab1109…` block 603346
- Hub role: **none**
- OP_RETURN: `Public key as private key trace [X]`
- puzzle #110: `12JzYkkN76xkwvcPT6AWKZtGX6w2LAgsJg` (997 sats)
- hits: [{'type': 'watch', 'label': 'puzzle_110'}, {'type': 'puzzle', 'bits': 110}]

### `b0a92ea5ae2a58bd…` block 603355
- Hub role: **none**
- OP_RETURN: `<<< Good luck to everybody reading this >>>`
- puzzle #110: `12JzYkkN76xkwvcPT6AWKZtGX6w2LAgsJg` (1636 sats)
- hits: [{'type': 'watch', 'label': 'puzzle_110'}, {'type': 'puzzle', 'bits': 110}]

## Hub touches via relay-cluster counterparties
- Counterparties scanned: **16**
- Hub-touching txs found: **526**
- block 602793 `22ff6e1b1a0292a5…` hub=output hits=none
- block 613447 `2011b0e513b1ab27…` hub=output hits=none
- block 613447 `be9820f4d281a4a0…` hub=output hits=none
- block 613449 `852125c3f98fe8ea…` hub=output hits=none
- block 613449 `c5ea3d9c9b2f83b1…` hub=output hits=none
- block 613449 `09be265e539c3b3f…` hub=output hits=none
- block 613453 `e86d86c98ca4ca31…` hub=output hits=none
- block 613454 `14cdd6bfca1c5454…` hub=output hits=none
- block 613456 `424c8a7d3aaaf262…` hub=output hits=none
- block 613461 `01917215ebdbb213…` hub=output hits=none
- block 613461 `f67cdab87285cc00…` hub=output hits=none
- block 613464 `ab65faf248fdb36c…` hub=output hits=none
- block 613467 `e7ecdff19de702b9…` hub=output hits=none
- block 613469 `9718fcde23dc262a…` hub=output hits=none
- block 613469 `6a592b06827ebaec…` hub=output hits=none
- block 613470 `2ce9dfd84f0fab80…` hub=output hits=none
- block 613470 `417a5ae734dbf10c…` hub=output hits=none
- block 613472 `6c5b5b1d23946acc…` hub=output hits=none
- block 613474 `5582b0fb855862a1…` hub=output hits=none
- block 613474 `7f2905bfa6ce6d88…` hub=output hits=none

## Key block scans (hub involvement)
- block 590421: **1** hub txs
- block 601711: **1** hub txs
- block 601716: **1** hub txs
- block 602793: **1** hub txs
- block 603346: **1** hub txs
- block 603347: **1** hub txs
- block 603348: **1** hub txs
- block 603355: **1** hub txs
- block 614834: **1** hub txs

## Interpretation
- Hub is a **liquidity/service address**, not the puzzle author.
- Hub **batch-pays** relay intermediaries (`1EdsfeWN…`) and btckeygen path (`3P7iVby9…`).
- **No** Aranyn hex, DER-r, or trace OP_RETURNs originate from hub txs in campaign window.
- Puzzle math path unchanged: ECDLP on Block 1 R / trailing-66 window.