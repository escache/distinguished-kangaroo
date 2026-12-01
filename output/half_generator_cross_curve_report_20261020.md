# Applying the puzzle decomposition to the half-generator pattern

## Exact computation

Run `python3 -m research.analysis.half_generator_cross_curve_20261020` from the project root. The script reads the four standard curve parameters from OpenSSL, computes `H = ((n+1)/2)G` with its own affine point arithmetic, and checks `2H = G`, `nG = O`, and each curve equation. Raw values and cubic coefficients are in `half_generator_cross_curve_20261020.json`.

| Curve | bit length of x(H) | x(H) | first cubic coefficient c1 |
|---|---:|---|---:|
| secp160k1 | 159 | `48ce563f89a0ed9414f5aa28ad0d96d6795f9c62` | 0 |
| secp192k1 | 187 | `554123b78ce563f89a0ed9414f5aa28ad0d96d6795f9c66` | 0 |
| secp224k1 | 166 | `3b78ce563f89a0ed9414f5aa28ad0d96d6795f9c63` | 0 |
| secp256k1 | 166 | `3b78ce563f89a0ed9414f5aa28ad0d96d6795f9c63` | 0 |

The last two **x-coordinates are exactly equal as integers**, although they belong to different fields and have different y-coordinates. All four x-coordinates share the 39-hex-digit internal string `8ce563f89a0ed9414f5aa28ad0d96d6795f9c6`. Thus the pattern is real and consistent with coordinated generator selection. This computation does not establish the historical selection process.

## What our decomposition says

Applying `decompose_full` to these **public x-coordinates** gives exact, reversible coefficients. In particular c1=0 for all four; the 224/256 coefficients match at every depth because their x-coordinate is identical. This is a consequence of the low numerical x-values and equality, respectively. It is not a predictor of any private scalar. The four curves are a hand-selected family, so a range-matched statistical test on them would not justify a puzzle-key prediction.

For secp256k1, `G=2H`. Any puzzle target `Q=kG` therefore also equals `(2k)H`. This changes the generator label and multiplies the unknown scalar by two modulo the same group order; it does **not** reduce the discrete-log search space. Conversely `Q/2=kH`, with an easily computed point `Q/2`, still has unknown scalar `k`. The 166-bit size of x(H) does not mean H has a 166-bit unknown private key: its scalar is the known 256-bit integer `(n+1)/2`.

## Finite assertion and limits

The verified assertion is the coordinate pattern and the listed cubic decomposition on four standard generators. The non-claim is that this gives a relation between Bitcoin puzzle private keys or a cross-curve map for their targets. A useful next test would require an explicit proposed construction tying the puzzle creator's scalar-generation process to these half-generator points, followed by validation on solved keys before touching #71 or #140.
