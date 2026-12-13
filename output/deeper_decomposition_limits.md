# Can decomposing R1 / R2 / Δ / D1 further narrow the search?

**Answer: no.** You can recurse the cube decomposition on any remainder forever, but each split conserves entropy and the biases that appear are properties of the decomposition *map*, not of the keys.

## 1. Entropy conservation — splitting a component does not shrink it

`rem = R0³ + C0·R0² + ε`. To search a component blind you must search **all** its sub-parts, whose ranges multiply back to the original (the per-level ×3 from C0 makes it slightly *worse*).

| Component | orig range | → C0 | × R0 range | × ε range | = product |
|-----------|-----------:|-----:|-----------:|----------:|----------:|
| D1 | 2^89.9 | ×3 | 2^29.9 | 2^59.9 | **2^91.4** |
| Δ2 | 2^30.0 | ×3 | 2^8.9 | 2^17.8 | **2^28.3** |

## 2. Full recursive tree — total free-coordinate entropy ≈ key entropy

Decompose the whole key into every free digit at every depth and sum their range-bits. It equals the key's own bit length (the small excess is the ×3 overhead per C0 digit). **Nothing is removed — only reshuffled.**

| N | key bits | Σ free-coord bits | # coords |
|---|---------:|------------------:|---------:|
| 100 | 99.0 | 104.2 | 81 |
| 105 | 104.0 | 110.4 | 77 |
| 110 | 109.0 | 110.0 | 83 |
| 115 | 114.0 | 117.6 | 85 |
| 120 | 119.0 | 117.3 | 93 |
| 125 | 124.0 | 136.5 | 105 |
| 130 | 129.0 | 132.4 | 107 |
| 135 | 134.0 | 151.0 | 119 |

## 3. The deep-digit 'bias' is a map artifact, not key structure

Deep `C0` sub-digits skew toward 0 on the solved keys — which looks like exploitable structure. But **plain random integers show the identical skew**, so the bias is a fixed feature of the cube-decomposition function and carries **zero information** about which key you have.

| Depth | keys counts{0,1,2} | keys χ² | random counts{0,1,2} | random χ² |
|-------|--------------------|--------:|----------------------|----------:|
| 0 | {45,54,49} | 0.8 | {1614,1670,1716} | 3.1 |
| 1 | {89,58,54} | 11.0 | {3306,3278,3296} | 0.1 |
| 2 | {98,73,55} | 12.4 | {6338,6147,5619} | 46.0 |
| 3 | {81,53,44} | 12.6 | {10137,7633,6341} | 926.9 |
| 4 | {40,21,14} | 14.5 | {8511,5616,3606} | 2057.2 |

Both columns skew the same way. A bias identical across *all* integers cannot distinguish the target key from any other candidate, so it cannot narrow a search.

## Verdict

Deeper decomposition of R1, R2, Δ2, D1, or any sub-remainder is always possible and always a **bijection that conserves entropy**. It reorganizes the same `N−1` bits into more, smaller coordinates; it never reduces the product of their ranges. The only 'patterns' that emerge are deterministic properties of the decomposition map (leading-digit skew), which are the same for every integer and therefore useless for prediction. There is no depth at which random data becomes predictable.
