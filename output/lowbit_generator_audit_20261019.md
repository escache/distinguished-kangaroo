# Exact low-bit generator checks

## Target and assumptions

If each puzzle value is `2^(N-1) + (w_N mod 2^(N-1))`, then puzzle N reveals the low `N-1` bits of its pre-mask value `w_N`. The tests below use only bits that this mask preserves. They test *consecutive direct outputs* of particular generator families. They do not test hashed outputs, skipped generator states, a fresh seed per puzzle, or every possible source of low entropy.

## Direct affine recurrence

For puzzles 9–12, the observed low bytes are `211, 2, 131, 123`. Any direct affine recurrence `x_(N+1) = a*x_N + c (mod 256)` that fits the first three has the unique parameters `a=79, c=229`. It predicts `82` for puzzle 12, while the observed byte is `123`. Thus no consecutive affine recurrence modulo 256 fits even these four values. Any wider affine recurrence modulo a power of two would induce one modulo 256, so that direct-output family is also excluded under the stated mask and indexing assumptions.

Reproduce: `python3 -m research.analysis.affine_lowbits_check_20261019`.

## Binary linear state of at most 32 bits

The 69 low bits of solved puzzles 2–70 have Berlekamp–Massey linear complexity **33**. Independently, Gaussian elimination of the order-32 recurrence equations reaches full rank 32 and an inconsistent equation at puzzle 66. A consecutive binary linear state with at most 32 bits and a linear output bit would generate a recurrence of order at most 32, so that family is excluded under the same assumptions. This includes a direct low bit from a 32-bit GF(2)-linear state transition; it does not exclude nonlinear output functions or states wider than 32 bits.

For context, 2,000 fair-bit controls (seed 20261019) had mean linear complexity 34.73; 8.85% had complexity at most 33. The observed complexity is not a statistically compelling anomaly in the random direction or evidence for a 33-bit generator.

Reproduce: `python3 -m research.analysis.lowbit_linear_state_20261019`. Raw bits and control summary: `lowbit_linear_state_20261019.json`.

## Conclusion and continuation

These are exact rejections of two narrow, explicit mechanisms. They produce no seed, and they do not establish that the puzzle source had full entropy. The earlier remainder holdout also gave no predictive signal. The next discriminating test requires a specified generator with its output encoding and puzzle-index schedule fixed *before* comparing it with higher-index known keys. The current known data cannot refute an arbitrary 64-bit linear state from one output bit per puzzle: the 69-bit sequence is too short for that general claim.

Input CSV SHA-256: `d8f84ac0c35bc4f10b163ed9ee6b21538a393d943e734fdca8726d846b23b7c4`. Script SHA-256: affine `8a5a17c095c218e6468e424e28cc20e629201d1e32082b405922b07869bf8b1d`, linear `99e42fbafc474769e452759e6039afdb239de710582376d699010fdfc2658a88`. Result JSON SHA-256: `d4a50dbd2d44deaf444bef21ff86717e59e7ea2093c88bc70a02effc5d8a6290`.
