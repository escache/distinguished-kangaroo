# Bitsavers-derived methods report

## What was searched and how

The frozen mechanical corpus pass used the index at `/tmp/bs_pdf_index.txt`
and the approved mirror `rsync://eldanna.ocaml.nl/bitsavers`. It did **not**
perform a recursive crawl or bulk fetch from `bitsavers.org` (the site bans
that access pattern). The pass covered 606 PDFs with text sidecars and 22
files without usable text: 445 of the 839 Stanford CS TR OCR files, Xerox PARC
133, ACM collected algorithms 3, IBM SSP 3, IBM Cambridge Scientific Center 7,
and IBM 1130 subroutines 15. Stanford was capped at 445 by the time limit.
DEC tech reports and MIT AIM/LCS were skipped, as were the filename-filtered
thinkingMachines/Cray branches. The provenance copies are in
`research/scans/bitsavers_corpus/`.

The module and its backtest are additive and analysis-only. They do not alter
`kangaroo.py`, `ctheory.py`, reduction, collision detection, or GPU export
semantics. Numeric measurements are written to
`output/bitsavers_methods_backtest.json` and `.md`.

## Evidence table

| Document | ID | URL | Verbatim OCR quote | Pipeline stage |
|---|---|---|---|---|
| The Analysis of Hashing Algorithms | CSL-76-3 | [PDF](https://bitsavers.org/pdf/xerox/parc/techReports/CSL-76-3_The_Analysis_of_Hashing_Algorithms.pdf) | “In this thesis we relate the performance of hashing algorithms to the notion of” | DP store |
| Sorting and Searching: Errata and Addenda | STAN-CS-73-392 | [PDF](https://bitsavers.org/pdf/stanford/Stanford_CS_TR_Collection_2025-12-12/OCR/CS-TR-73-392-ocr.pdf) | “The birthday paradox apparently originated in unpublished work of” | DP store |
| A Universal Random Number Generator | STAN-CS-73-334 | [PDF](https://bitsavers.org/pdf/stanford/Stanford_CS_TR_Collection_2025-12-12/OCR/CS-TR-73-334-ocr.pdf) | “numbers in the interval [0,1) is presented in ANSI standard Fortran.” | D₁ kangaroo |
| Interval Arithmetic Determinant Evaluation | STAN-CS-68-96 | [PDF](https://bitsavers.org/pdf/stanford/Stanford_CS_TR_Collection_2025-12-12/OCR/CS-TR-68-96-ocr.pdf) | “R. Smith have shown how interval arithmetic” | R₂ prediction |
| Efficient Calculation of All Possible Regressions | 36.Y12 | [PDF](https://bitsavers.org/pdf/ibm/cambridgeScientificCenter/36.Y12_CSC_Efficient_Calculation_of_All_Possible_Regressions_196611.pdf) | *(no usable OCR text in the frozen sidecar)* | R₂ prediction |
| Least Squares, Singular Values and Matrix Approximations | STAN-CS-67-73 | [PDF](https://bitsavers.org/pdf/stanford/Stanford_CS_TR_Collection_2025-12-12/OCR/CS-TR-67-73-ocr.pdf) | “SINGULAR VALUE DECOMPOSITION” | R₂ prediction |
| Von Neumann’s Comparison Method | STAN-CS-72-254 | [PDF](https://bitsavers.org/pdf/stanford/Stanford_CS_TR_Collection_2025-12-12/OCR/CS-TR-72-254-ocr.pdf) | “von Neumann's method of generating random samples” | R₂ prediction |
| Algorithms for Matrix Multiplication | STAN-CS-70-157 | [PDF](https://bitsavers.org/pdf/stanford/Stanford_CS_TR_Collection_2025-12-12/OCR/CS-TR-70-157-ocr.pdf) | “Matrix multiplication and 1ts special cases occur very frequently” | big-int mulmod |

The quotes above are copied from the corresponding frozen `.txt` sidecars.
The report IDs and URLs identify the exact PDF paths used by the registry.

## Method table

The measured values below are populated from the end-to-end backtest output.
Tier I methods are direct numerical checks; Tier II methods are comparative
or falsification-oriented; Tier III methods are exploratory or adjacent.

| Method | Tier | Measurement |
|---|---:|---|
| `dp_hash_probe_model` | I | Predicted vs measured probe means at α = 0.5, 0.75, 0.9 |
| `birthday_dp_collision` | I | √(πM/2) versus fixed-seed Monte Carlo |
| `urand_jump_table` | II | LCG mean/spread versus power-of-two table; optional live smoke |
| `interval_arithmetic_r2_window` | II | Enclosure half-width divided by calibrated band |
| `all_possible_regressions_r2` | III | Best subsets and current `fused_r2` strict LOO MAPE; source OCR unavailable |
| `svd_least_squares_r2` | II | Orthogonalized versus normal-equation coefficients and LOO MAPE |
| `von_neumann_rejection_r2` | III | Acceptance rate and KS-style statistic |
| `karatsuba_strassen_cost` | III | Four-limb word-count crossover estimate |

### Measured values

- **DP hash probes:** at measured load factors 0.499/0.737/0.891, predicted
  successful-search means were 1.386/1.848/2.558 and measured means were
  1.284/1.844/2.365. All three were within 15% (`pass=true`).
- **Birthday collision:** for M=4096 and 4,000 fixed-seed trials, the
  √(πM/2) expectation was 80.212 stored points and Monte Carlo mean was
  81.588 (1.72% relative error, pass). The JSON also tabulates each solved
  puzzle's D₁ leaf width, `optimal_dp_bits`, implied M, expected DP count,
  and 2.08√W estimate.
- **LCG jumps:** for W=2¹⁴, target mean was 64, LCG mean 63.34375 with
  relative spread 0.2520; URAND's frozen listing yields IA ≡ 5 (mod 8) and
  odd IC. The existing power-of-two table mean was
  134,217,727.96875 with relative spread 3.1091. No live smoke was run by
  default (`run_kangaroo=False`). A manual smoke using the hook recovered the
  known keys at widths 2⁸ and 2¹⁰; the 2¹⁴ case was not included in the
  bounded report run because the pure-Python smoke exceeded the fast-pass
  budget. The power-of-two table is width-independent by design; moreover,
  production's hot path is the native/Rust kangaroo, so the large mean-jump
  figure is not evidence that production jumps are mistuned.
- **Interval arithmetic:** at N=105, outward propagation through the predictor
  blend produced an enclosure half-width of about 2.8e-11, or
  4.58e-13 of the calibrated ±2% band. The independent exact anchor check
  used `gmpy2.iroot` across N=1..160 and L=3..8, with no disagreements. The
  anchor term enters the enclosure as a one-ulp point interval rather than
  being propagated through its own internals, so the figure is a lower bound on
  accumulated rounding — still twelve orders of magnitude short of mattering.
- **All possible regressions:** strict pre-target LOO over N≥95 evaluated
  all 511 subsets. The best reported subset was `gap5`, MAPE 2.0988% over
  9 targets. The comparison field is explicitly named
  `fused_r2_mape_in_sample_constants`: its 0.7100% uses hardcoded constants
  fit on all solved keys, including the target, and is not like-for-like.
  With only nine targets these MAPEs are noisy; no default was changed.
- **Least squares:** Householder-QR coefficients were
  `(0.1121229128, -0.1603310334)` and normal-equation coefficients were
  `(0.1121229128, -0.1603310334)`, agreeing to about 7.6e-13 relative
  (normal-equation conditioning is still harmless at this size). The design
  condition number was 1037.39; the single strict pre-target LOO MAPE was
  1.0757%, compared with the hardcoded
  `(0.111534, -0.091765)` constants. No constants were changed.
- **Rejection sampler:** fixed-seed acceptance was 0.2194 and the KS-style
  statistic was 0.1318 over 1,000 samples and 9 residuals. This is
  explicitly exploratory.
- **Karatsuba/Strassen cost:** the four-limb estimate is 16 schoolbook word
  products versus 9 recursive Karatsuba products, with an estimated
  crossover at 8 limbs. This is a rule-of-thumb next-power-of-two estimate
  assuming linear Karatsuba overhead, not a measured crossover. At 4×64-bit
  limbs it does not pay off; no implementation was added.

## False-positive audit

Keyword hits are not evidence of cryptanalytic relevance by themselves.
Concrete false positives include “Captain Kangaroo” in the shortlist, a
“distinguished points” hit in unrelated graphics/calculus material, and
“elliptic” in unrelated numerical-analysis text. These are retained as
mechanical evidence but are not interpreted as support for an ECDLP method.

The frozen corpus pass found no document containing anything resembling
C-Theory’s nested cubic decomposition. This is consistent with the existing
`research/scans/search_bitsavers_ctheory.py` negative conclusion.

## Limitations

The Stanford OCR set is partial, OCR can distort equations and identifiers,
and several requested subtrees were skipped. Hash and birthday measurements
are finite simulations, while regression measurements depend on the solved
puzzle corpus and strict pre-target availability. The jump-table comparison
does not claim a production replacement, and the arithmetic section makes no
implementation claim. Nothing here weakens the secp256k1 ECDLP assumption.
