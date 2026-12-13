# Wolfram Key-Mixing Results

The earlier scripts were not found in the searched project directories. These
are new, executed experiments, not a reconstruction of the lost experiment.

## What Was Executed

The sweep used all 83 solved keys in `data/puzzle_targets.csv`, including puzzle
1. Each key initializes a 256-cell periodic binary ring. All 256 elementary rules
were tested with four operations after every CA step: no injection, XOR with the
key, addition of the key modulo 2^256, and one-bit left rotation followed by XOR.
States were recorded at steps 1, 4, and 16. Three matched-bit-length random
corpora provided controls. This produced 3,072 configurations and 1,019,904 rows.

## Follow-Up Result

The initial largest mean-distance difference was Rule 185 with key addition at
step 4. A follow-up used 1,000 fresh random corpora per matching convention.
Distances below are mean numbers of changed bits from the starting key.

| Region | Known keys | Same-length random controls | Random controls also matching low four bits |
| --- | ---: | ---: | ---: |
| All 256 bits | 103.157 | 127.172 | 126.838 |
| Within each key's bit width | 17.952 | 17.905 | 17.941 |
| High zero-padding region | 85.205 | 109.267 | 108.897 |

The difference is concentrated in the padding, not in the key-width region.
Matching the low four bits does not explain that padding difference. Under the
same-length controls, 27 of 1,000 corpora have full-width mean distance at or
below the observed value. This is an exploratory rank, not selection-adjusted
significance: the configuration was chosen after examining 3,072 alternatives.
The result does not demonstrate a private-key recovery shortcut.

## Concrete Example: Puzzle 70

Input key (hex, leading zeros omitted): `349b84b6431a6c4ef1`.
Rule 185 is applied before adding that same key at each step.

| Step | Changed key-width bits | Changed padding bits |
| --- | ---: | ---: |
| 1 | 38 | 186 |
| 2 | 41 | 186 |
| 3 | 36 | 0 |
| 4 | 36 | 0 |

Final state (hex, leading zeros omitted): `1288e3913fea623a17`.
This example shows why full-width distance can look dramatic: 186 padding bits
switch behavior while the key-width distance barely changes.

## Inspectable Evidence

- [332 known-key step records in plain CSV](output/wolfram-followup-001/known_key_steps.csv)
- [Follow-up statistics and all random-corpus means](output/wolfram-followup-001/results.json)
- [Full sweep summary](output/wolfram-mix-001/results.json)
- [Full sweep outcomes, gzip JSON Lines](output/wolfram-mix-001/outcomes.jsonl.gz)
- [Validated follow-up execution manifest](output/wolfram-followup-001/manifest.json)
- [Follow-up implementation](shor_sim/wolfram_followup.py)

All 1,019,904 archived rows were parsed and counted. The 83 selected known-key
outcomes were recomputed and matched the archive. Their 332 intermediate steps
also matched an independent cell-by-cell implementation. Other configurations
were not independently recomputed in this follow-up. Six engine/mixing tests
passed in the original sweep. The follow-up execution manifest validates.

To rerun the follow-up directly, create a new output directory, then run:

```bash
python3 -m shor_sim.wolfram_followup --output PATH_TO_NEW_OUTPUT_DIRECTORY
```

The input archive and CSV must remain at their recorded project paths. Random
seed: 20260910. Interpreter: Python 3.13.5. The manifest records exact inputs,
hashes, execution command, and resource limits for the completed run.
