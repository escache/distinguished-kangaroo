# Generator candidates checked against every unsolved puzzle through #160

Run `python3 -m research.analysis.generator_all_unknown_targets_20261020`. The machine-readable result is `output/generator_all_unknown_targets_20261020.json`.

The verifier first recomputed compressed public keys and HASH160 values for **all 83 solved keys**; all 83 match the target database. It then checked each fixed generator-derived private-key candidate against the recorded compressed public key where known, otherwise against the recorded compressed-public-key HASH160.

Ten fully specified models were evaluated at **all 77 unsolved tiers through #160**: two SplitMix64 four-draw word orders, and eight Lehmer models combining multipliers 16807/48271, eight/nine 31-bit draws per key, and two word orders. That is **770 target-identity checks**. **Zero matched.**

The one-draw SplitMix64 model fixes only the low 64 bits. For the nine unsolved tiers where at most 16 further bits remain below the forced leading bit (#71, #72, #73, #74, #76, #77, #78, #79, #81), all **97,216** consistent private keys were enumerated and checked against their target HASH160. **Zero matched.** Higher tiers require exponentially more enumeration under that incomplete model; no claim is made about them.

These models already failed held-out solved keys. The direct target scans add the narrower fact that none of their evaluated candidates happens to solve any checked unknown. They do not rule out other seeds, generators, byte schedules, masks, or the unenumerated high bits of the one-draw model.
