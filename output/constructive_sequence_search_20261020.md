# Constructive sequence search checkpoint

## Target

Find one explicit generator, seed or recoverable state, wallet-key assembly, tier-to-index mapping, and leading-bit mask that reproduces the solved puzzle keys and predicts held-out solved tiers before touching an unsolved key. Fitting only the training keys or their cubic coefficients is insufficient.

The [2017 self-identified creator statement](https://bitcointalk.org/index.php?topic=1306983.msg18765941) says the keys were consecutive outputs of a deterministic wallet with a leading `000...0001` mask and says there is no intended pattern. It does not identify the wallet, seed, exact mask operation, or derivation path.

## New constructive candidate tested

`python3 -m research.analysis.splitmix64_mask_sequence_20261020` tests a single SplitMix64 output stream as the source of each puzzle key's low 64 bits under the exact proposed mask `P_N=2^(N-1)+(K_N mod 2^(N-1))`. Solved tier 65 exposes a full low 64-bit word. The script inverts SplitMix64's output permutation to recover its state at that tier, then predicts every other solved key without refitting. It checks both one 64-bit draw per wallet key and four draws per 256-bit wallet key.

| Draws per key | Matches / 81 other solved tiers | First full-width holdout |
|---:|---:|---|
| 1 | 1 / 81 | #66 fails |
| 4 | 0 / 81 | #66 fails |

This rejects those direct SplitMix64 assembly schedules, conditional on the mask. The single low-tier match in the one-draw case is not meaningful; #66, the first exact 64-bit holdout, already fails. Raw predictions and input hashes are in `splitmix64_mask_sequence_20261020.json`.

## Direct target checks

The criterion is an actual matching address or public key. `python3 -m research.analysis.splitmix64_target_check_20261020` applies the recovered SplitMix64 state to the unknown targets. Under the one-draw model, #71 has only six additional low bits beyond the predicted low 64, so **all 64** keys consistent with that prediction were checked against #71's compressed-public-key HASH160: **zero matches**. The four-draw model generates one full masked candidate for each of two word orders. Neither candidate matches #71's HASH160 or #140's recorded public key. The result is `output/splitmix64_target_check_20261020.json`.

`python3 -m research.analysis.park_miller_target_check_20261020` fixes a 31-bit Park–Miller wordstream from #65's known low 31 bits. Eight- and nine-word assembly, each in both word orders, produce four full candidates per target under the same mask. **None** matches solved #66, #71's HASH160, or #140's public key. The result is `output/park_miller_target_check_20261020.json`. This is a direct rejection of those fully specified Park–Miller layouts; it does not exclude different processing around that RNG.

The earlier archive checks likewise reject direct lagged-addition, Park–Miller, and specific raw wordstream layouts. They do not rule out hashed or hardened deterministic-wallet outputs. The current data do not identify a unique generator: many keyed pseudorandom functions can produce sequences compatible with partial masked observations. A successful route needs a concrete candidate wallet algorithm and state/seed evidence, or a state-recovery method that predicts multiple high-tier solved keys from disjoint lower-tier observations.
