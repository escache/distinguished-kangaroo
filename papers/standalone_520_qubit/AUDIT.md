# Audit and Scope

## Claim under audit

At 256 bits, the paper's parameterised sensitivity model reports 520 logical
register qubits, 16,842,752 abstract modeled operations, 524,288 chosen
critical-path layers, and (under the stated surface-code conventions) 650,000
data-patch physical qubits, 0.5244255 seconds in the conditional many-factory
service-rate model, and 2,315.8784 seconds in the conditional one-factory
service-rate model.

## Exact computation

The authoritative implementation is `shor_sim/quantum.py`.

- Logical qubits: `2*b + ceil(log2(b))`.
- Abstract operations: `b**3 + b**2` (the QFT term is not converted to Toffolis).
- Depth: `8*b**2` chosen critical-path layers.
- Per-gate distance: the analytic ceiling is rounded to the least odd
  distance, giving `d=25` for `p_phys=1e-3`, `p_th=1e-2`, and `p_L=1e-12`.
- Data-patch count: `2*d**2` per logical qubit; factories, routing, buffers,
  and syndrome ancillas are excluded.
- Timing: `(depth + 5.5*d)*1e-6` seconds for 1 microsecond cycles, versus
  `gates * 5.5*d*1e-6` for one serial factory.

The total-failure alternative is independently implemented and gives `d=21`
and `458,640` data-patch qubits for a `1e-3` whole-circuit budget at 256 bits;
the budget is distributed as `epsilon_L = 1e-3 / G_total`.

## Checks performed

`python3 -m pytest tests -q` passed the focused quantum tests: 18 passed.
`python3 checks/exhaustive_bsgs_validation.py` checked 76,114 coprime pairs
for `3 <= N <= 500` with zero failures. The release files used for that run
are identified by `checks/artifacts/implementation_snapshot.sha256`.
The 20-generation seeded loop run completed successfully, reached bit lengths
`11, 15, 19, 23, 27, 28`, and held at the 28-bit cap with 1.000 success in
each generation. A seeded order benchmark agreed with the implementation's
order invariant for all tested rows.

## Interpretation limits

These finite runs validate the implementation and the reported bounded
outputs; they do not prove a universal runtime bound or a complete physical
architecture. The 520 count excludes reversible-arithmetic workspace. The
650,000 count is data-patch-only. The BSGS extrapolation in the paper is an
order-of-magnitude estimate for that subroutine only, not a measured 256-bit
computation or a claim about the best classical factoring algorithms.

The Babbush et al., Chevignard et al., and Luo et al. entries are external
comparison anchors. They are not credited as authors of the 520-qubit result.
