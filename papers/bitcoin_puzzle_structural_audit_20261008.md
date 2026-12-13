# What Structural Analysis Can Establish in a Bitcoin Puzzle Search

## Audits of decomposition, scalar coverage, and negative evidence

**Authors:** [Add author names]  
**Affiliations:** [Add affiliations]  
**Status:** Working research paper, 2026-10-08  
**Scope:** Public Bitcoin puzzle research and related bounded key-recovery studies

## Abstract

Public Bitcoin puzzle challenges provide a useful setting for evaluating claims about elliptic-curve discrete-logarithm search because many targets have known scalar intervals, some solved instances provide ground truth, and each proposed candidate can be checked against a public cryptographic target. This paper audits a research program that combined nested integer decompositions, statistical ranking of scalar components, distinguished-point metadata analysis, early-coinbase signature scans, and bounded weak-entropy searches. The later local corpus contains 160 targets, 83 recorded solved keys, and 77 unknown targets; all 83 recorded solutions pass the repository's local secp256k1 verification. This verifies consistency with the local targets, not authorship, discovery provenance, or current on-chain balances. Puzzle #135 is solved in this later corpus, contrary to the July 2026 manuscript. Puzzle #71 remains address-only in the local data, so interval discrete-log algorithms cannot be applied directly without its public key.

The central mathematical finding is a boundary between representation and information. C-Theory's nested integer-root and cubic-remainder operations reconstruct known scalars exactly, but the operations are lossless re-encodings. The missing step is a method for extracting the unknown scalar components from a public point $Q=kG$ without enumerating their possibilities. Statistical audits likewise distinguish component ranking from useful search coverage. Earlier leave-one-out summaries contained coefficient leakage. A strictly forward $R_2$ predictor covered 7 of 9 known targets in a ±2% window for $N=95,100,\ldots,135$, against exact uniform interval mass of 4.7355 expected hits. In a separate fixed-family synthetic-null test, the strongest observed rule was an interval-midpoint window; its familywise plus-one tail estimate was 0.0128 within the 75-rule family, but this retrospective test does not correct for all hypothesis selection across the research program or validate prediction for a future target. An operational audit of 96 exported $D_1$ intervals covered 0 of 7 held-out known keys and only 1.634 × 10⁻¹² of the #140 scalar interval under a uniform baseline.

Other bounded investigations found no verified target match in tested distinguished-point interpretations, no demonstrated nonce-reuse recovery in the sampled early-coinbase signatures, and no funded-address hit in the specified exhaustive $2^{32}$-seed Milk Sad scan. **The audited experiments reported here did not recover any of the 77 targets that remained unknown in the September corpus.** Puzzle #135 was already listed as solved in the later dataset; its discovery is outside the experiments evaluated here. The contribution is a reproducible account of what these representations, rankings, and searches establish—and of the evidence still required before they can support a key-recovery claim.

**Keywords:** Bitcoin Puzzle; secp256k1; elliptic-curve discrete logarithm; Pollard kangaroo; scalar interval; synthetic null; reproducibility; negative result

## 1. Introduction

Bitcoin's secp256k1 signature system relies on the difficulty of recovering a private scalar $k$ from a public point $Q=kG$. A public puzzle changes the problem by publishing a target and restricting the scalar to an interval. If the target public key is known and the interval width is $W$, Pollard's interval kangaroo method has expected work on the order of $\sqrt{W}$ group operations; the original method is explicitly an interval discrete-log algorithm [Pollard, 1978](https://www.ams.org/mcom/1978-32-143/S0025-5718-1978-0491431-9/S0025-5718-1978-0491431-9.pdf). For an address-only target, the public key is not directly available: candidate scalars must instead be mapped to public keys and checked through the address hash.

The research audited here explored whether the known solved keys and auxiliary data could do more than define a generic interval search. The work included a nested cubic decomposition called C-Theory, predictors for a derived scalar component $R_2$, selected $D_1$ intervals for kangaroo searches, interpretations of a distinguished-point binary artifact, and scans for signature or weak-entropy failures. The project accumulated many experiments, reports, and candidate relationships. That breadth creates a methodological risk: exact identities, selected correlations, range overlaps, and conditional search costs can appear more conclusive than they are unless each claim is tied to a precise test and a verifiable endpoint.

This paper consolidates later audits that corrected several earlier claims. In particular, it treats exact reconstruction as an arithmetic property rather than evidence of key prediction; identifies leakage in older $R_2$ leave-one-out reports; assesses predictor performance against the scalar mass actually searched; and separates conditional work inside a selected interval from the probability that the interval contains the key. It also updates the corpus status: the July manuscript marked #135 unsolved, while the later corpus records #135 as solved and locally verifies its key.

The paper asks four questions:

1. Which facts about the puzzle corpus and recorded solutions were verified locally?
2. Does C-Theory extract information about an unknown scalar from its public point, or does it only re-encode known integers?
3. How much predictive evidence remains after leakage checks, scalar-mass accounting, and a fixed-family null calibration?
4. What did the related metadata, signature, and weak-entropy investigations establish within their stated scope?

The contributions are deliberately evidentiary rather than algorithmic:

- A dated corpus and target-type audit that separates public-key-known interval ECDLP targets from address-only targets.
- An exact mathematical interpretation of C-Theory as a lossless scalar representation, with the missing cryptanalytic implication stated explicitly.
- Reanalysis of $R_2$ ranking and selected $D_1$ search intervals using forward evaluation, exact interval mass, and synthetic uniform controls.
- A consolidated statement of bounded negative results and reproducibility limits across metadata, early-coinbase signatures, and weak-entropy scans.

The analyses reported here did not recover any of the 77 targets that remained unknown in the September corpus. Puzzle #135 was already listed as solved in the later dataset; its discovery is outside the revalidation experiments evaluated here. This is not a proof that future recovery is impossible or a claim about current balances.

## 2. Challenge model and corpus

### 2.1 Public-key and address targets

Let $G$ be the generator of the secp256k1 subgroup of prime order $n$. A private scalar $k$ produces the public point $Q=kG$. Puzzle $N$ supplies a range, conventionally $[2^{N-1},2^N-1]$, and either a public key or a Bitcoin address derived from the public key. The curve parameters are specified in SEC 2, version 2.0 ([SECG, SEC 2](https://www.secg.org/sec2-v2.pdf)).

When $Q$ is known, the task is an interval ECDLP. When only an address $A$ is known, the public point has been hidden behind a HASH160-derived address. A candidate scalar can still be verified by computing $kG$, serializing the public key in the relevant form, and comparing its HASH160, but the target point required by kangaroo or baby-step giant-step is not directly given. Learning a public key from a spend would change the available problem instance; this paper does not assume such a spend occurs.

### 2.2 Local corpus snapshot

The 2026-09-18 feasibility revalidation reported 160 puzzle rows: 83 with recorded private scalars and 77 without. Each of the 83 recorded solutions passed local secp256k1 verification against the recorded curve target; the audit reported no invalid interval widths. Five unknown rows had exposed public keys (#140, #145, #150, #155, and #160), while 72 unknown rows were address-only, including #71. These are properties of the local dataset snapshot. They do not establish current blockchain balances or the identity of any solver.

The #135 row is a material version correction. It is recorded as solved in the later corpus, and a separate local narrowing audit reports that its scalar verifies against the recorded target. The July 2026 manuscript's statement that #135 was unsolved is stale. The exact scalar is omitted here because the paper's argument does not require publication of private-key material.

Puzzle #71 has $2^{70}$ candidates in its local interval and no public key in the dataset. This means a classical interval ECDLP algorithm cannot be launched directly from the available record. It does not mean that $2^{70}$ candidate HASH160 computations are mathematically impossible; it means that the known-public-key kangaroo route does not apply to the present address-only data.

## 3. Methods

### 3.1 Verification and interval accounting

Recorded solved scalars were checked with the repository's local secp256k1 implementation against recorded public targets. Interval calculations use exact integer endpoints. Define $R_2=\lfloor k^{1/9}\rfloor$. An inclusive prediction band $[a,b]$ corresponds exactly to the scalar interval $[a^9,(b+1)^9-1]$, intersected with the puzzle's advertised range. The fraction of the scalar interval covered by a predictor is therefore calculated by integer interval intersection, not by treating an $R_2$ percentage window as having the same percentage mass in scalar space.

Local verification is necessary for checking a candidate against the local target, but it is not independent implementation diversity. The audits discussed here used one local EC implementation for the reported full-corpus verification; an independent second implementation was not part of the cited feasibility revalidation.

### 3.2 C-Theory and the representation–recovery distinction

The first C-Theory layer can be stated without approximation. For an integer $k\geq1$, set $R_1=\lfloor k^{1/3}\rfloor$ and define integers $C_1,D_1$ by Euclidean division:

$$k-R_1^3=C_1R_1^2+D_1,\qquad 0\leq D_1<R_1^2.\tag{1}$$

This equation uniquely determines $C_1$ and $D_1$, and hence reconstructs $k$. Deeper layers apply analogous root and remainder operations to derived components; for the audited ninth-root statistic, $R_2=\lfloor k^{1/9}\rfloor$. The decomposition routines therefore exactly re-encode known integers.

This exactness is not evidence that the representation can be read from $Q=kG$. A decomposition algorithm whose input is the scalar has already received the unknown quantity. For a public-key target, the required operation would be an algorithm that takes $Q$ and extracts the decomposition digits, or a validated predictor that narrows them enough to reduce total work. The 2026-09-20 exact-arithmetic review identifies this extraction step as the missing implication. It also shows why the exact identity itself is not a cryptanalytic result: a canonical root and remainder procedure is a lossless re-encoding, not a reduction in the number of candidate scalars.

Coefficient restrictions observed in finite puzzle corpora must also remain empirical. The bound $C_1\in\{0,1,2\}$ is not a universal identity: from $k<(R_1+1)^3$, we have $k-R_1^3\leq3R_1^2+3R_1$, so $C_1$ can equal 3. The exact arithmetic review gives explicit counterexamples. Likewise, deep anchors that are deterministic functions of the puzzle bit length $N$ supply tier labels but do not reveal an unknown key's digits.

### 3.3 $R_2$ predictor audit

The audit evaluated percentage windows around $R_2$ predictions by comparing observed hits with exact scalar interval mass. Earlier reports described leave-one-out performance, but the 2026-09-08 review found coefficient leakage: a production global regression used data through #135 and was not refitted within each fold. Those older leave-one-out figures are therefore not independent estimates of prospective prediction accuracy.

The later forward-only variant evaluated predictions for targets $N=95,100,\ldots,135$ using earlier solved rows for the fit. The resulting comparisons remain retrospective, because the research family and analysis choices were informed by the same historical corpus. They are reported as measured diagnostics, not as prospective guarantees.

For familywise calibration, the main 2026-10-08 test compared the strongest observed score in a fixed family of 75 rules with the corresponding maximum over 5,000 independent uniform synthetic scalar corpora. The family included prescribed cutoffs, percentage windows, top-$K$ windows, and predictor centers. A separate slice sensitivity analysis searched contiguous slices and a different fixed family over 2,000 synthetic corpora. These are two analyses with overlapping target data, not independent replications. The empirical plus-one tail estimate and Wilson interval quantify behavior only under the named family and its synthetic null. Neither adjusts for every predictor, window, or theory explored elsewhere in the repository.

### 3.4 $D_1$ interval coverage

The 2026-09-08 operational audit reconstructed 96 exported $D_1$ intervals for each of seven known-public-key targets (#105 through #135) and checked whether each known scalar was inside the union. For #140, it measured the exact integer width of the union relative to the target interval. This measures coverage before any kangaroo work. A per-slot kangaroo cost is conditional on the key lying in that slot; it is not the expected cost of solving the whole target unless a justified prior or coverage statement connects the selected slots to the key.

The check excluded each target from its direct calibration call, but did not remove every later solved key or undo all prior model-selection decisions. It is therefore an operational coverage diagnostic, not a fully blind validation of the entire research process.

### 3.5 Auxiliary investigations

The distinguished-point (DP) binary investigation parsed curve-valid x-coordinates and distance fields, then tested proposed interpretations against recorded puzzle targets. The early-coinbase signature work searched a bounded sample for demonstrated nonce reuse or directly recoverable keys. The Milk Sad/libbitcoin study exhaustively enumerated a specified $2^{32}$ seed family against a dated funded-address index and specified derivation paths and address types. Each negative result is limited to its tested artifact, sample, derivation family, and snapshot.

## 4. Results

### 4.1 Corpus integrity and target classes

| Local snapshot result | Count or status |
|---|---:|
| Puzzle target rows | 160 |
| Recorded solved scalars | 83 |
| Unknown targets | 77 |
| Recorded solved scalars passing local curve-target verification | 83/83 |
| Unknown targets with exposed public keys | 5 |
| Unknown address-only targets | 72 |
| Invalid interval widths reported by the audit | 0 |

The #135 status change is a reminder that research papers must pin claims to data versions. A correct historical report can become factually obsolete when a puzzle is solved or when the local corpus changes. The date and scope of every status statement matter.

### 4.2 C-Theory: exact reconstruction without extraction

The decomposition routines reconstruct known scalars exactly. This establishes the correctness of the arithmetic representation over the tested inputs, subject to the implementation and test coverage. It does not establish that the representation predicts an unknown scalar. The exact-arithmetic review concludes that no operation has been supplied to derive the unknown decomposition digits from the target point without enumerating their candidate values.

Accordingly, exact round trips and empirical coefficient frequencies are not counted as reductions in ECDLP complexity. The representation may help organize candidate sets or make experimental bookkeeping clearer, but those uses require a separate, measured interval-coverage or work-reduction result.

### 4.3 $R_2$: observed hits versus interval mass

For 44 solved targets with $N\geq40$, the 2026-09-08 audit found that the older percentage windows had observed counts close to the exact uniform interval-mass expectation:

| Window around the reported predictor | Observed hits | Uniform interval-mass expectation |
|---|---:|---:|
| ±1% | 28 | 26.88 |
| ±2% | 32 | 31.17 |
| ±3% | 34 | 36.52 |
| ±5% | 42 | 43.19 |

The strictly forward version produced 7 hits in 9 targets from #95 through #135 for a ±2% $R_2$ window, compared with 4.7355 expected hits from exact scalar mass. It missed #110 and #125. This is a small retrospective excess for that particular evaluation; it does not make the band reliable enough to exclude the complement, and it does not identify a scalar.

The familywise synthetic-null test selected the interval-midpoint ±2% rule for $N\geq95$ as the strongest observed rule within the tested 75-rule family. It covered 9/9 observed targets, while the exact uniform interval-mass expectation was 4.8743. Among 5,000 independent synthetic corpora, 63 family maxima met or exceeded the observed score. The plus-one estimate was 0.0128, with a 95% Wilson interval of approximately [0.0099, 0.0161].

This result is evidence that the selected observed statistic was unusual relative to the specified synthetic null and fixed rule family. It is not a prospective validation, does not show that the challenge creator sampled from a non-uniform distribution, and does not account for all historical analyses or hypothesis selection in the repository. The model being the interval midpoint is also a descriptive predictor choice, not an identified mechanism for the key-generation process. A separate 440-rule slice sensitivity analysis reported a best 10/10 midpoint window over #90–#135 with a 0.0265 plus-one tail estimate; because it overlaps the same corpus and applies another selection family, it is a sensitivity analysis rather than an independent replication.

### 4.4 Exported $D_1$ intervals do not cover the known keys

The 96 exported $D_1$ intervals covered **0 of 7** known scalars across #105–#135. For #140, the union of those intervals represented $1.634\times10^{-12}$ of the full scalar interval under the uniform baseline. This is a coverage failure for the tested export, not merely an unfavorable runtime estimate.

The result changes how earlier per-slot cost calculations should be read. A low conditional cost for one $D_1$ slot is useful only if there is independent evidence that the key lies in that slot. The measured coverage does not provide that evidence. The #140 coverage fraction is a uniform-baseline fraction, not a posterior probability for the actual key, because uniform key generation has not been established as a fact about the puzzle corpus.

### 4.5 DP metadata, Block 1, and weak-entropy scans

| Investigation | Bounded result | What it does not establish |
|---|---|---|
| DP binary parsing | 11 curve-valid x-coordinates and 4 distance fields; tested interpretations yielded no verified puzzle-key matches | Range overlap between a metadata value and a puzzle interval is not scalar equality |
| Block 1 / Aranyn signature | One relation of the form $w=A+Bd\pmod n$ | One equation in two unknowns does not determine either scalar |
| Early-coinbase signature sample | No demonstrated nonce-reuse recovery in the scanned sample | No conclusion about signatures outside the sample |
| Milk Sad/libbitcoin scan | Exhaustive $2^{32}$ seed enumeration on specified paths/address types against a dated funded-address index; zero funded hits | No exclusion of other entropy failures, paths, types, indices, or later chain state |

The DP analysis is particularly susceptible to a visual or numerical coincidence: a 138-bit integer or one of its slices can fall inside a puzzle interval because the interval itself is large. The tests reported here did not verify those values as target scalars. The chain scan and signature work are likewise bounded evidence, not an exhaustive statement about every early Bitcoin key.

The Milk Sad scan is stronger within its narrow domain because it enumerated its entire stated seed space and validated the scanner with test vectors and spiked-index controls. Its scope remains limited to the enumerated derivation variants and the dated funded-address index described in `output/milksad_cuda_sweep.md`.

## 5. Discussion

### 5.1 Representation, prediction, coverage, and recovery are different claims

The audited work motivates four distinct evidence levels:

1. **Representation:** A known scalar can be transformed into another exact description and reconstructed.
2. **Prediction:** A rule places a derived component near the observed value on held-out data.
3. **Coverage:** The union of candidate intervals contains a measured fraction of scalar space and, ideally, covers held-out known scalars at a stated rate.
4. **Recovery:** A candidate is found and independently verified against the target public key or address.

Evidence at one level does not imply the next. Exact decomposition does not imply component prediction. Component prediction does not imply useful scalar-space coverage. A small interval's conditional kangaroo cost does not imply that it contains the key. A numeric value inside an advertised range does not imply a cryptographic match. This distinction is the paper's main methodological conclusion.

### 5.2 What the familywise result means

The fixed-family null test is more informative than an uncorrected comparison of one chosen window because it repeats the maximization over the stated rule family for every synthetic corpus. It still answers a narrow question: how often would the best score among those 75 rules be at least as large under independent uniform scalar corpora? Its plus-one estimate is not the probability that the predictor is true, not the chance of solving #140, and not a correction for all explorations that preceded the test.

The test also relies on the synthetic null. If the puzzle generator introduced dependence, selection, or a non-uniform distribution, the null might not represent that process. Conversely, finding a retrospective excess does not identify which mechanism, if any, caused it. A useful follow-up would freeze a rule and test it on genuinely untouched data, but no future solved key is guaranteed to become available on a research schedule.

### 5.3 Target-specific implications

For #71, the current local record is address-only. The direct route would be candidate HASH160 testing over its interval or acquisition of the target public key through a public event. No result here supplies either a key or a better-founded prior.

For exposed-public-key targets #140 and above, interval kangaroo is mathematically applicable, but the relevant search space remains enormous. The audited $D_1$ export does not justify substituting its small conditional intervals for the full target interval. These findings do not rule out a future algorithm, generator disclosure, implementation flaw, or independently justified prior; they do rule out treating the tested intervals as already validated coverage.

Block 1/Aranyn is a separate target from the numbered puzzle set. Its one-signature relation remains underdetermined without another independent equation or a distinct constraint. The relationship is not evidence that a solved puzzle key can be reused for Block 1.

### 5.4 Implications for future search spending

Before launching a costly search over selected intervals, a study should report (i) exact scalar coverage, (ii) held-out interval coverage at the same search budget, (iii) the null mass of the selected intervals, (iv) the full family of rules tried, and (v) conditional versus whole-target work. In this project, the 0/7 $D_1$ coverage diagnostic fails a basic precondition for interpreting per-slot runtime as a useful whole-target route. Future compute should be gated on a frozen rule that clears coverage and null-calibration criteria, rather than on algebraic exactness or a low cost per selected slot.

## 6. Limitations and threats to validity

**Corpus size and selection.** The solved set is finite and not a random sample drawn under a known protocol. Results from solved targets may not generalize to unsolved targets, and puzzle number order need not represent the order in which keys were created or became known.

**Historical leakage and model selection.** Earlier $R_2$ leave-one-out reports used coefficients informed by later keys. The later forward evaluation removes direct target leakage but cannot erase historical choices of predictors, windows, and target ranges. The familywise test corrects only within its fixed 75-rule family; it does not account for every hypothesis in the research history.

**Synthetic null.** The uniform synthetic corpora provide a reproducible reference distribution, not a verified model of the puzzle creator's sampling procedure. The p-value is conditional on independent uniform scalars and the tested rule family.

**Implementation independence.** The local verification and exact arithmetic checks use repository code. The cited corpus revalidation did not independently cross-check every curve operation with a second implementation or an external library.

**Dated and evolving data.** Puzzle solved status, funded-address indices, and chain outputs change over time. The reported corpus and scan counts must be understood as dated snapshots. The workspace also contains historical reports with conclusions later corrected; the paths listed below identify the newer audits used for this paper.

**Bounded negative results.** Zero hits rule out only the tested candidates, intervals, metadata slices, derivation paths, address types, signatures, and snapshots. They are not proofs that all possible structural relations, weak entropy failures, or future recovery methods are absent.

## 7. Ethics and responsible reporting

The numbered puzzles are public cryptographic challenges, but conclusions must still distinguish challenge targets from unrelated funded wallets. This paper does not publish unknown-key guesses, seed phrases, WIFs, or transaction instructions. It does not claim ownership of any funds, identify a puzzle creator, or assert current balances from dated scans. A candidate should be considered recovered only after it independently matches the target curve point or address hash under a separately checked implementation.

Negative results are reported with their tested scope so that readers do not interpret them as global impossibility claims. Historical on-chain counts are labeled snapshots. Cost claims are stated as conditional where applicable, and no compute deployment or transaction broadcast is represented as part of the cited audits.

## 8. Conclusion

The audited research provides a clearer account of what a large collection of algebraic decompositions, ranking experiments, metadata scans, and signature studies can establish. The corpus verification confirms 83 recorded solved keys against the local curve targets and updates #135's status to solved. C-Theory reconstructs known scalars exactly, but its nested integer decompositions do not extract unknown digits from a public point. After correction for coefficient leakage, $R_2$ windows show a modest retrospective signal under one forward test and a selected-family excess under a specified synthetic null; neither validates a future search prior. More directly, the exported $D_1$ intervals covered none of seven held-out known scalars, undermining the claim that their conditional work estimates describe a practical whole-target route.

The DP, early-coinbase, Block 1, and Milk Sad investigations likewise produced bounded findings rather than an unknown puzzle key. The central result is therefore negative but useful: **the experiments audited here did not recover any target that remained unknown in the September corpus or demonstrate a validated reduction of the target ECDLP.** The later corpus separately records #135 as solved; its recovery is not a result of the revalidation experiments in this paper. Future progress requires new target-specific information, a reproducible generator relation, a validated implementation weakness, or a prospective predictor whose scalar coverage is demonstrated before compute is committed.

## Appendix A. Reproducibility and artifact index

The following paths are relative to the repository root. Result files and manifests should be preserved together; the two October family tests use different rule families and must not be combined as independent replications.

### A.1 Exact intervals and search coverage

For an integer statistic $R=\lfloor k^{1/m}\rfloor$, the set of scalars mapping to one value $r$ is the half-open-root block $[r^m,(r+1)^m-1]$ in inclusive integer notation. A reported band $R\in[a,b]$ thus maps to $[a^m,(b+1)^m-1]$. For a puzzle range $I=[L,U]$, its exact scalar coverage is

$$\operatorname{cov}(I,[a,b])=\frac{\max\{0,\min(U,(b+1)^m-1)-\max(L,a^m)+1\}}{U-L+1}.\tag{2}$$

For multiple selected intervals, the numerator is the cardinality of their union after clipping and merging overlaps; summing individual widths without merging can overcount. This distinction is why narrow-slot runtime and whole-target coverage are reported separately. The uniform baseline in this paper is a counting reference over the advertised scalar range. It is not a claim that the challenge keys were sampled independently and uniformly.

### A.2 Reproduction commands and interpretation

Run commands below from the repository root in an environment compatible with the manifests. Preserve the result directory and its manifest together. The reports are not all regenerated by one command: several are historical analyses tied to dated input snapshots, and the current manuscript synthesizes them rather than silently rerunning them against possibly changed data.

| Analysis | Recorded command or reproduction entry point | Interpretation boundary |
|---|---|---|
| C-Theory exact arithmetic | `python3 checks/ctheory_math_20260920.py` (the historical manifest records a bounded runner) | Exact arithmetic on stated ranges and corpus; not an unknown-key search |
| Forward predictor family | `python3 checks/ctheory_forward_familywise_20261008.py --result checks/artifacts/ctheory_forward_familywise_20261008_midpoint/result.json` | Repeats the fixed 75-rule maximum test and 5,000 synthetic corpora |
| Slice-family sensitivity | `python3 checks/ctheory_forward_slice_family_20261008.py --result checks/artifacts/ctheory_forward_slice_family_20261008/result.json` | Overlapping retrospective sensitivity family; not independent replication |
| Narrowing and $D_1$ coverage | `python3 scripts/audit_narrowing_20260908.py` | Reconstructs the dated operational audit; not fully blind to prior selection |

When an environment, dependency, or input snapshot differs from the manifest, a rerun is a new experiment and should be labeled as such. Success means that the command completed; mathematical interpretation remains subject to review.

| Claim | Primary local artifact(s) |
|---|---|
| 160-row corpus and 83/83 local verification | `output/FEASIBILITY_REVALIDATION_20260918.md`; `data/puzzle_targets.csv`; `kangaroo_solver/puzzle_db.py`; `kangaroo_solver/secp256k1.py` |
| Exact arithmetic and missing C-Theory implication | `output/CTHEORY_MATH_REVIEW_20260920.md`; `checks/ctheory_math_20260920.py` |
| Forward predictor and remainder checks | `output/CTHEORY_FORWARD_RESEARCH_20260920.md`; `checks/ctheory_forward_null_20260920.py`; `checks/ctheory_remainder_precision_20260920.py` |
| Leakage and interval-mass/slot-coverage audit | `output/narrowing_audit_20260908.md`; `scripts/audit_narrowing_20260908.py`; `output/narrowing_audit_20260908.json`; `output/narrowing_audit_20260908.manifest.json` |
| 75-rule synthetic family test | `checks/ctheory_forward_familywise_20261008.py`; `checks/artifacts/ctheory_forward_familywise_20261008_midpoint/result.json`; adjacent `manifest.json` |
| 440-rule slice sensitivity test | `checks/ctheory_forward_slice_family_20261008.py`; `checks/artifacts/ctheory_forward_slice_family_20261008/result.json`; adjacent `manifest.json` |
| Earlier bounded falsification results | `output/non_bruteforce_audit_20260831.md`; `output/puzzle_unlock_relationships.md` |
| Milk Sad scope and controls | `output/milksad_cuda_sweep.md`; `output/weak_entropy_address_scan.md` |
| Early coinbase snapshot | `output/early_50btc_spent_scan.md`; `output/recoverable_bitcoin_scan.md` |

The October 8 familywise manifest records Python 3.13.5, MT19937 seeded with 20261008, 5,000 synthetic corpora, the tested target indices, and the fixed rule family. The slice-family manifest records its own seed, corpus count, and family. These experiments are retrospective and should be reproduced from their exact scripts and input snapshots before reuse.

## References

1. J. M. Pollard, “Monte Carlo Methods for Index Computation (mod p),” *Mathematics of Computation*, 32(143), 918–924, 1978. [DOI: 10.1090/S0025-5718-1978-0491431-9](https://doi.org/10.1090/S0025-5718-1978-0491431-9).
2. Standards for Efficient Cryptography Group, *SEC 2: Recommended Elliptic Curve Domain Parameters*, Version 2.0. [Specification](https://www.secg.org/sec2-v2.pdf).
3. Repository audit reports and reproducibility artifacts listed in Appendix A.

---

*JEV assisted with initial prose drafting. All numerical claims and interpretations in this manuscript were reconciled against the listed local artifacts; JEV output was not treated as evidence.*
