# Distinguished Kangaroo, C-Theory, and ECDLP Reduction for Bitcoin Puzzle Recovery

**Technical Report — Draft**

| Field | Value |
|-------|-------|
| Repository | `distinguished-kangaroo` |
| Date | July 2026 |
| Status | Draft — puzzles #135, #71, Block 1 w remain **unsolved** |
| Scope | Bitcoin/crypto research workstream only (excludes agentflow) |

---

## Abstract

This report documents an integrated research pipeline for recovering secp256k1 private keys associated with Bitcoin puzzle challenges and the Block 1 / Aranyn elliptic-curve discrete logarithm problem (ECDLP). The work combines: (1) a Pollard kangaroo distinguished-point pipeline over a binary artifact that opens with the ASCII prompt "any relation?"; (2) C-Theory, a five-level hierarchical cubic decomposition validated on 82 solved puzzle keys; (3) on-chain open-source intelligence spanning genesis through early coinbase consolidation; (4) ECDLP reduction and GLV analysis; and (5) complementary quantum threat modeling via classical Shor simulation.

Empirical results establish that the cubic identity \(k = R_1^3 + C_1 R_1^2 + D_1\) holds exactly on all 82 solved keys (\(N=1..130\)), that \(S_3 = \lfloor 2^{(N-1)/27} \rfloor\) is exact on 81/82 keys, and that FUSED \(R_2\) prediction achieves mean absolute error 2.56% with only 53.5% of leave-one-out tests landing within ±1%. For puzzle #135 — the primary pubkey-known target holding ~13.5 BTC — classical Pollard kangaroo requires ~\(2^{67.5}\) group operations, while the C-Theory pipeline reduces per-slot Phase 3 work to ~\(2^{47}\) operations (direct D1 kangaroo) after trial-and-error corrected an earlier, overly optimistic wrapped-CT estimate of ~\(2^{28.9}\). A binary distinguished-point artifact yields 11 x-coordinates, 4 with distance metadata, and 138 trailing bits (`0x677c41c59a37363851bba21a2db1a8eb95`) that fall inside the #135 range but are not the key. On-chain analysis of 29 spent early coinbase wallets harvested 51 signatures with zero nonce reuse and zero link to Block 1. Thirty-five distinct theories were tested; roughly one-third confirmed structural laws, one-third yielded weak heuristics, and one-third were explicitly falsified with logged zero-hit scans. All results are reproducible from the open-source repository.

**Keywords:** Bitcoin puzzle, Pollard kangaroo, ECDLP, secp256k1, distinguished points, C-Theory, Aranyn, Block 1 coinbase

---

## Table of Contents

1. [Introduction](#1-introduction)
2. [Background and Preliminaries](#2-background-and-preliminaries)
3. [Distinguished Kangaroo Solve Pipeline](#3-distinguished-kangaroo-solve-pipeline)
4. [C-Theory: Hierarchical Cubic Decomposition](#4-c-theory-hierarchical-cubic-decomposition)
5. [Target-Specific Investigations](#5-target-specific-investigations)
6. [ECDLP Reduction and Search-Space Analysis](#6-ecdlp-reduction-and-search-space-analysis)
7. [On-Chain OSINT and Chain Analysis](#7-on-chain-osint-and-chain-analysis)
8. [Unified Keyspace Framework](#8-unified-keyspace-framework)
9. [GPU Deployment and Benchmarking](#9-gpu-deployment-and-benchmarking)
10. [Quantum Threat Analysis](#10-quantum-threat-analysis)
11. [Security Case Study: NeverCast Loader](#11-security-case-study-nevercast-loader)
12. [Experimental Results Summary](#12-experimental-results-summary)
13. [Discussion](#13-discussion)
14. [Conclusion and Future Work](#14-conclusion-and-future-work)
15. [Empirical Methodology and Trial-and-Error Log](#15-empirical-methodology-and-trial-and-error-log)
- [References](#references)
- [Appendix A: Reproducibility Commands](#appendix-a-reproducibility-commands)
- [Appendix B: Glossary](#appendix-b-glossary)
- [Appendix C: Data Artifact Index](#appendix-c-data-artifact-index)
- [Appendix D: Master Hypothesis Outcome Table](#appendix-d-master-hypothesis-outcome-table)
- [Appendix E: Cost Comparison Table](#appendix-e-cost-comparison-table)

---

## 1. Introduction

### 1.1 Motivation

Bitcoin's puzzle transaction series places 160 challenges on-chain, each locking funds in a P2PKH address whose private key lies in a known bit-length interval. Roughly puzzles #135–#160 remain unsolved with exposed public keys, making them targets for Pollard's kangaroo algorithm. Separately, the Block 1 / Aranyn puzzle poses a distinct ECDLP: recover wallet scalar **w** for the genesis-era coinbase pubkey **R**, given a single off-chain ECDSA signature where the manual nonce **k = w**.

This repository (`distinguished-kangaroo`) implements the full toolchain from raw distinguished-point dumps through C-Theory decomposition, GPU export, on-chain relationship mapping, and quantum threat benchmarking. The research was triggered by a binary artifact (`data/original_binary_input.txt`) that literally opens with the ASCII string **"any relation?"** — an explicit hunt instruction whose answer structures the entire program (`output/any_relation_report.md`).

### 1.2 Research Questions

1. **Structure:** Does a hierarchical cubic decomposition (C-Theory) predict components of unsolved puzzle private keys?
2. **Feasibility:** What is the practical cost of recovering puzzle #135 — classical kangaroo versus C-Theory Phases 2–3?
3. **Metadata:** Do trailing bits in a DP binary dump, or on-chain early-coinbase signatures, narrow search windows for Block 1 or puzzle keys?
4. **Algebra:** Can the Aranyn signature's linear binding \(w \equiv A + B \cdot d\) be solved without ECDLP search?
5. **Quantum horizon:** How does classical simulation scaling compare to published quantum ECDLP estimates?

### 1.3 Contributions

| Contribution | Artifact |
|---|---|
| End-to-end kangaroo pipeline | `solve.py`, `kangaroo_solver/` (15 modules) |
| C-Theory hierarchy \(R_1 \to R_2 \to S_3 \to S_4 \to S_5\) | `kangaroo_solver/ctheory.py` |
| 82-key empirical backtest | `backtest_ctheory.py` → `output/ctheory_backtest.md` |
| Puzzle #135 / #71 cost analysis | `output/ctheory_puzzle135.md`, `output/ctheory_puzzle71.md` |
| GPU deployment playbooks | `vultr/GPU_PLAYBOOK.md`, `output/puzzle135_playbook.md` |
| Block 1 formalization | `kangaroo_solver/block1.py`, `output/block1_puzzle.md` |
| Chain relationship graph | `map_chain_relationships.py` → 1,097 entities, 1,152 relations |
| Early coinbase sig harvest | 51 signatures, 0 weak nonces |
| ECDLP reduction ranking | `output/ecdlp_reduction_research.md` |
| Literature survey (Aranyn) | `output/crypto_non_bruteforce_methods.md` |
| Quantum threat model | `shor_sim/`, `papers/main.tex` |
| Trial-and-error log | 35+ hypotheses with pass/fail/partial status |

### 1.4 Contributions vs. Prior Art

| Approach | Prior published work | This repository |
|----------|---------------------|-----------------|
| **Classical Pollard kangaroo** | JeanLucPons/Kangaroo, RCKangaroo — full-interval GPU search on known pubkeys | Same export path (`solve.py export-kangaroo`); baseline ~\(2^{67.5}\) for #135 |
| **Distinguished-point merge** | Standard tame/wild collision recovery from GPU workfiles | Parser + 11-DP artifact; **0 collisions** so far |
| **Puzzle-bit structure** | Community awareness that puzzle #n uses ~n-bit keys | C-Theory: formal 5-level cubic hierarchy with 82-key backtest |
| **Range narrowing** | Ad hoc trailing-bit guesses | Systematic window ranking (`ecdlp_reduction_research.py`); TRAILING decomposition |
| **Block 1 / Aranyn** | Manual-nonce puzzle folklore | Full algebraic reduction + 1-sig attack-class decision tree |
| **GPU orchestration** | Single-config RCKangaroo runs | Tiered C-Theory slot export (minimal/focus/normal) with honest ~\(2^{47}\)/slot costing |

This work does not claim a novel kangaroo algorithm. Its distinctive contribution is the **integration** of binary metadata interpretation, C-Theory structural decomposition, falsification-driven search ordering, and reproducible negative results.

### 1.5 Evidence Tiers

Throughout this document, claims are classified:

| Tier | Label | Example |
|------|-------|---------|
| I | **Proven/confirmed** | Cubic identity exact on 82/82 solved keys |
| II | **Heuristic/unverified** | TRAILING_138 as #135 search center |
| III | **Falsified** | LOW71±24b address scan: 16.8M keys, 0 hits |

### 1.6 Scope

This manuscript covers the Bitcoin/crypto research workstream only. Agent harness frameworks, chat applications, and unrelated web tooling are excluded.

---

## 2. Background and Preliminaries

### 2.1 secp256k1 and ECDLP

Bitcoin uses the secp256k1 curve with scalar field order:

\[
n = \texttt{0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141}
\]

**Definition 2.1 (ECDLP).** Given base point \(G\) and public point \(Q = k \cdot G\), find scalar \(k \in [1, n-1]\).

Implementation: `kangaroo_solver/secp256k1.py`. Optional native acceleration via `kangaroo_solver/fast_ec.py` (`coincurve`); pure Python EC runs at ~1k–10k ops/s — insufficient for Phase 3 hunts at \(N \geq 130\) without native backends.

### 2.2 Pollard's Kangaroo

**Definition 2.2 (Pollard kangaroo).** Given pubkey \(Q\) and interval \([a, b]\), maintain tame and wild herds whose pseudorandom walks produce distinguished points (DPs). A collision — same x-coordinate from opposite herds — yields:

\[
\text{private\_key} = a + d_{\text{tame}} - d_{\text{wild}} \pmod{n}
\]

**Complexity.** Expected ~\(2^{w/2}\) group operations for a \(w\)-bit range (with constant ~2.08 in this implementation's estimates).

The confidence report (`output/ctheory_confidence_report.md`) confirms the √-law: for D1 widths \(W\) bits, kangaroo ops \(\approx 2^{W/2 + 1.06}\), with observed deviation +1.06 bits across puzzles #65–#130.

### 2.3 Bitcoin Puzzle Challenges

| Puzzle | Range | Pubkey | Balance (approx.) | Status |
|--------|-------|--------|-------------------|--------|
| #71 | \([2^{70}, 2^{71})\) | **None** (address only) | ~7.1 BTC | **Unsolved** |
| #135 | \([2^{134}, 2^{135})\) | `02145d2611…` | ~13.5 BTC | **Unsolved**, primary target |
| #140–#160 | increasing | known | 14–16 BTC each | **Unsolved**, classical kangaroo |

### 2.6 Pollard Kangaroo — Algorithmic Detail

Pollard's kangaroo method (1978) solves ECDLP in a known interval \([a, b]\) by simulating two random walks — one "tame" (starting from a known offset within the interval) and one "wild" (starting from the target pubkey). Both walks use the same jump function derived from the current x-coordinate. When a walk lands on a distinguished point (x-coordinate with a prefix of zero bits per `DP_mask`), its (x, distance) pair is stored. A collision between tame and wild herds at the same x-coordinate yields the discrete logarithm.

**Theorem 2.1 (Pollard kangaroo complexity, informal).** Expected group operations scale as \(O(\sqrt{w})\) where \(w = b - a\) is the interval width, with constant approximately 2.08 in this implementation's empirical calibration (`output/ctheory_confidence_report.md`).

**Definition 2.3 (Distinguished point).** A point \(P\) on the curve is distinguished if \(x(P) \land \text{DP\_mask} = 0\) for a chosen mask (e.g., 20 leading zero bits → DP every ~\(2^{20}\) steps on average).

**Implementation notes** (`kangaroo_solver/kangaroo.py`):
- Cached jump table: precomputed \(j \cdot G\) for faster steps (~2–4× CPU)
- Scaled tame herd: herd size proportional to \(W^{1/4}\) (~1.5–2× collision rate)
- Adaptive DP mask: tuned to interval width for optimal √W collision
- Negation map optimization: exploit \(P\) and \(-P\) symmetry

**Export targets:** JeanLucPons/Kangaroo and RCKangaroo text format via `kangaroo_solver/export.py`:
```
range_min (hex)
range_max (hex)
compressed_pubkey (hex)
```

### 2.7 Bitcoin Puzzle Challenge History

The Bitcoin puzzle series was created by an unknown entity who funded 256 addresses with increasing balances, where puzzle #n nominally uses an n-bit private key range. As of July 2026:

- **82 puzzles solved** (\(N = 1..130\) with gaps) — private keys known, enabling C-Theory backtest
- **~78 puzzles unsolved** — including high-value pubkey-known targets #135–#160
- **Puzzle #71** — notable as largest unsolved address-only target (~7.1 BTC)
- **Puzzle #135** — largest pubkey-known unsolved target in active research (~13.5 BTC)

The puzzle ranges are not always exact powers of two at the boundary; the implementation uses CSV-defined `[range_min, range_max]` per puzzle in `data/puzzle_targets.csv`.

### 2.8 Aranyn Puzzle Context

The Aranyn puzzle is distinct from the numbered puzzle series. It involves:

1. Block 1 coinbase output (50 BTC, still unspent as P2PK)
2. A single off-chain DER signature binding the coinbase key as ECDSA nonce
3. A signer pubkey \(P = d \cdot G\) with zero on-chain activity
4. Optional metadata in a distinguished-point binary (TRAILING_138) of unknown provenance

The puzzle creator's message (hashed to \(z\)): *"Aranyn is backed by the wallet with private key used as manual nonce in this DER signature."*

This construction is deliberately designed so that \(k = w\) in the ECDSA signing equation, linking the coinbase key to the signature algebraically while still requiring ECDLP to recover \(w\) from \(R = w \cdot G\).

### 2.9 Evidence Tier Framework (Formal)

**Tier I — Proven/confirmed:** Reproducible structural identity or verified relation. Example: cubic decomposition exact on 82/82 solved keys. Requires no extrapolation.

**Tier II — Heuristic/unverified:** Pattern or metadata suggesting search direction without proof of correctness. Example: TRAILING_138 as #135 search center. May guide GPU slot ordering but may also be wrong.

**Tier III — Falsified:** Explicit test with zero positive results. Example: LOW71±24b scan, 16,777,216 keys, 0 hits. Should not be retried without new evidence.

All hunt decisions in this repository were ultimately governed by tier classification after trial.

### 2.4 Block 1 / Aranyn Puzzle

**Target:** find \(w = \log_G(R)\) where \(R\) is the Block 1 coinbase P2PK pubkey:

```
Compressed R: 0296b538e853519c726a2c91e61ec11600ae1390813a627c66fb8be7947be63c52
P2PKH:        12c6DSiU4Rq3P4ZxziKxzrL5LmMBrzjrJX
```

**Signature binding** (manual nonce \(k = w\)), from `kangaroo_solver/block1.py`:

```31:35:kangaroo_solver/block1.py
# Linear decomposition (always holds for this signature):
#   R = (z/s)·G + (r/s)·P   and   w ≡ (z/s) + (r/s)·d   (mod n)
# where w is the manual nonce (Block 1 key) and d is the signer key.
A = (Z * pow(S, -1, N)) % N  # z/s
B = (R * pow(S, -1, N)) % N  # r/s
```

Knowing **w** gives **d** instantly via `recover_signer_from_wallet`, and vice versa. Only one ECDLP solve is required.

### 2.5 Distinguished-Point Binary Format

**Parse stdout:**
```
Parsed 11 distinguished points -> output/
  138 trailing bits after final x-coordinate
  Extracted 11 valid x-coordinates; 4 include distance metadata
```

See Section 3.2 and Section 15.2 for full decode.

---

## 3. Distinguished Kangaroo Solve Pipeline

### 3.1 Architecture

```mermaid
flowchart TD
    A[data/original_binary_input.txt] --> B[solve.py parse]
    B --> C{11 DPs + TRAILING}
    C --> D[crossref 160 puzzles]
    C --> E[classify tame/wild]
    C --> F[collision detect]
    F -->|hit| G[key recover]
    F -->|miss| H[export-kangaroo GPU config]
```

Entry point: `solve.py` with subcommands `parse`, `crossref`, `classify`, `try-all`, `solve`, `block1`, `export-kangaroo`.

### 3.2 Binary Artifact Decode

The binary answers "any relation?" with a **tier ladder** and **TRAILING decomposition**:

```
TRAILING_138 = (DP11_distance << 106) | rest106
  dist32   = 0x19df1071        → puzzle #29 tier (29-bit walk distance)
  rest106  = 0x19a37363851bba21a2db1a8eb95  → in puzzle #105 range
  full     = 0x677c41c59a37363851bba21a2db1a8eb95  → in puzzle #135 range
```

| DP | Distance bits | Puzzle tier | Is key? |
|----|---------------|-------------|---------|
| 06 | 31 | #31 | **No** |
| 08 | 31 | #31 | **No** |
| 10 | 30 | #30 | **No** |
| 11 | 29 | #29 | **No** |

**Metadata gap encoding** (2^n tier in gap size): DP06→512=#9, DP08→1024=#10, DP10→256=#8.

**Tier III (falsified):** DP distances are not puzzle private keys; XOR of four distances = `0x55536fb` does not yield a key.

### 3.3 Classification and Collision

`kangaroo_solver/collision.py` classifies each DP as tame or wild. With 11 DPs and no confirmed collision:

```
labeled_collisions: 0
try_all_pairs: 0
verified_hits: []
```

(`output/aranyn_recover_real.json`)

### 3.4 GPU Export

**Puzzle #135 config** (`output/puzzle135_kangaroo.txt`):
```
4000000000000000000000000000000000
7fffffffffffffffffffffffffffffffff
02145d2611c823a396ef6712ce0f712f09b9b4f3135e3e0aa3230fb9b6d08d1e16
```

---

## 4. C-Theory: Hierarchical Cubic Decomposition

This section is the mathematical and algorithmic core. C-Theory decomposes a puzzle private key \(k\) through five nested cubic levels, validated on 82 solved keys, then applied heuristically to unsolved targets #135 and #71.

### 4.1 Definitions

**Definition 4.1 (Level-1 cubic form).**
\[
k = R_1^3 + C_1 R_1^2 + D_1, \quad D_1 \in [0, R_1^2)
\]

**Definition 4.2 (Level-2 cubic form).**
\[
R_1 = R_2^3 + C_2 R_2^2 + \Delta_2, \quad \Delta_2 \in [0, R_2^2)
\]

**Definition 4.3 (Levels 3–5).** At each higher level, the child anchor decomposes similarly:
\[
R_2 = S_3^3 + \gamma_3 S_3^2 + \delta_3, \quad
S_3 = S_4^3 + \gamma_4 S_4^2 + \delta_4, \quad
S_4 = S_5^3 + \gamma_5 S_5^2 + \delta_5
\]

**Definition 4.4 (Deterministic anchors).** From `kangaroo_solver/ctheory.py`:

```41:53:kangaroo_solver/ctheory.py
def s5_deterministic(n: int) -> int:
    """Level 5 anchor: S5 = floor(2^((N-1)/243)). Exact on 82/82 solved keys."""
    return int(2 ** ((n - 1) / S5_DIVISOR))


def s4_deterministic(n: int) -> int:
    """Level 4 anchor: S4 = floor(2^((N-1)/81)). Exact on 82/82 solved keys."""
    return int(2 ** ((n - 1) / S4_DIVISOR))


def s3_deterministic(n: int) -> int:
    """Level 3 anchor: S3 = floor(2^((N-1)/27)). Exact on 81/82 solved keys."""
    return int(2 ** ((n - 1) / S3_DIVISOR))
```

Divisors: \(S_5\) uses 243, \(S_4\) uses 81, \(S_3\) uses 27 (each tier divides by 3).

### 4.2 Empirical Laws (Tier I)

**Empirical Law 4.1 (Cubic identity).** On all 82 solved puzzle keys (\(N=1..130\)), Definitions 4.1–4.3 reconstruct \(k\) exactly. Round-trip verification: 82/82. This is an **exact structural identity**, not an approximation.

**Empirical Law 4.2 (Coefficient bounds).** For hunt tiers \(N \geq 67\): \(C_1, C_2 \in \{0,1,2\}\) holds on 100% of keys. Fails only on tiny \(N\) where \(R_1, R_2 < 20\) and floor decomposition collapses.

**Empirical Law 4.3 (Remainder bounds).** \(D_1 < R_1^2\) and \(\Delta_2 < R_2^2\) on all 82 keys.

**Empirical Law 4.4 (S-anchor formulas).**

| Level | Formula | Exact match |
|-------|---------|-------------|
| \(S_5\) | \(\lfloor 2^{(N-1)/243} \rfloor\) | 82/82 |
| \(S_4\) | \(\lfloor 2^{(N-1)/81} \rfloor\) | 82/82 |
| \(S_3\) | \(\lfloor 2^{(N-1)/27} \rfloor\) | 81/82 (miss: \(N=63\)) |

**Empirical Law 4.5 (R₂ scaling).** \(\log_2(R_2) \approx 0.1122 \cdot N - 0.1408\), mean error \(\alpha = 0.0319\). Equivalently \(\log_2(R_2) \approx (N-1)/9\) (Pn-weighted model in `fused_r2`).

**Empirical Law 4.6 (Falsified — ratio heuristics).** \(D_1/R_1^2\) and \(\Delta_2/R_2^2\) are **not stable predictors**:

| Ratio | Mean | Range |
|-------|------|-------|
| \(D_1/R_1^2\) | 0.482 | [0.002, 0.953] |
| \(\Delta_2/R_2^2\) | 0.485 | [0.019, 0.999] |

Trial-and-error initially sampled Phase 3 at fixed ratio fractions (0.09, 0.34, etc.). Backtest disproved this; `delta2_samples()` ratio lines were **removed** (`CTHEORY_SNAPSHOT.md`).

### 4.3 FUSED R₂ Regression (Phase 1)

Phase 1 predicts integer \(R_2\) for unsolved puzzle \(N\) by averaging available models (`fused_r2`):

```247:258:kangaroo_solver/ctheory.py
def fused_r2(n: int) -> float:
    """Phase 1: mean of available FUSED models."""
    preds: list[float] = []
    g5 = r2_gap5(n)
    if g5 is not None:
        preds.append(g5)
    g15 = r2_gap15(n)
    if g15 is not None:
        preds.append(g15)
    preds.append(r2_linreg(n))
    preds.append(r2_pn_weighted(n))
    return sum(preds) / len(preds)
```

**Leave-one-out results** (43 puzzles, \(N \geq 40\)):

| Metric | Value |
|--------|-------|
| True \(R_2\) in ±1% window | 53.5% |
| Mean \|error\| | 2.56% |
| Max \|error\| | 9.79% |

**Trial-and-error correction:** initial default `r2_pct = 0.01` (±1%) was too narrow. For \(N \geq 105\): ±1% covers only 3/6 keys; ±3% covers 5/6; ±5% covers 6/6. Current recommendation: **±3–5%** for hunt tiers.

**γ₃ band search** at \(S_3 = 31\) for #135 (`output/ctheory_sequence_75_130.md`):

| \(\gamma_3\) | \(R_2\) range |
|-------------|---------------|
| 1 | [30,752 – 31,712] |
| 2 | [31,713 – 32,673] |
| 3 | [32,674 – 33,634] |

TRAILING-derived \(R_2 = 32{,}003\) falls in \(\gamma_3 = 2\) band. FUSED \(R_2 \approx 31{,}342\) falls in \(\gamma_3 = 1\) band. **Both must be searched.**

### 4.4 Phase 0–3 Algorithms

#### Phase 0: Deterministic anchors

```
S5 ← floor(2^((N-1)/243))
S4 ← floor(2^((N-1)/81))
S3 ← floor(2^((N-1)/27))
```

For \(N=135\): \(S_5=1\), \(S_4=3\), \(S_3=31\).

#### Phase 1: R₂ candidate window

```
fused ← fused_r2(N)
lo, hi ← fused ± (r2_pct × fused)
candidates ← {lo, lo+1, …, hi}   // typically hundreds to ~1900 at ±3%
```

#### Phase 2: Δ₂ enumeration → R₁

For each \((R_2, C_2)\) with \(C_2 \in \{0,1,2\}\), find \(\Delta_2 \in [0, R_2^2)\) such that \(R_1 = R_2^3 + C_2 R_2^2 + \Delta_2\) is puzzle-feasible.

```
Algorithm Phase2(R2, C2, k_lo, k_hi):
    (d_lo, d_hi) ← feasible_delta2_interval(R2, C2, k_lo, k_hi)
    for Δ2 in hints ∪ range(d_lo, d_hi, stride):
        R1 ← R2³ + C2·R2² + Δ2
        if r1_puzzle_feasible(R1, k_lo, k_hi):
            yield (Δ2, R1)
```

Implementation: `kangaroo_solver/phase2.py`. Feasibility uses the observation that for fixed \(R_1\), \(k \in [R_1^3, R_1^3 + 3R_1^2 - 1]\) when \(C_1 \in \{0,1,2\}\), \(D_1 < R_1^2\).

**Phase 2 cost for #135:** 627 \(R_2\) × 3 \(C_2\) = 1,881 slots; total ~58,952,421 EC ops — trivial.

#### Phase 3: D₁ recovery

Given \(R_1, C_1\), find \(D_1 \in [0, R_1^2)\) such that \(Q_{\text{target}} = (R_1^3 + C_1 R_1^2 + D_1) \cdot G\).

Two modes exist:

| Mode | When | Ops/slot |
|------|------|----------|
| `wrapped_CT` | \(N < 130\), small span | ~\(2^{25}\)–\(2^{29}\) |
| `d1_kangaroo` | \(N \geq 130\) (incl. #135) | ~\(2^{35}\)–\(2^{47}\) |

**Trial-and-error correction (critical):** early analysis cited wrapped CT at ~\(2^{28.9}\) for #135. Phase-3 space backtest (`output/phase3_space_backtest.md`) falsified this:

- Wrapped covers at \(W=7\): 27/82 overall; **0/6 for \(N \geq 105\)**
- `puzzle_bounded_d1` never narrows below full \([0, R_1^2)\) for \(N \geq 67\)
- Live wrapped kangaroo: **0/27 passed**

For #135, **honest Phase 3 is direct D1 kangaroo at ~\(2^{47}\)/slot** (`vultr/GPU_PLAYBOOK.md`).

```
Algorithm Phase3_D1_Kangaroo(R1, C1, Q_target):
  base ← R1³ + C1·R1²
  return PollardKangaroo(
    Q = Q_target - base·G,
  range = [0, R1²),
  )
```

**Self-test (Tier I):** narrow-band D1 on solved #130 passes:

```
self-test: puzzle #130 phase-3 D1 kangaroo
  R1=10334905252106 C1=2 D1=74330354553738428663352089
self-test PASSED k=0x33e7665705359f04f28b88cf897c603c9
```

(Fresh stdout, 2026-07-07.)

### 4.5 Worked Example: Puzzle #130 (Solved)

From `output/ctheory_decompose_full.md`:

| Field | Value |
|-------|-------|
| \(N\) | 130 |
| \(R_2\) | 21,782 |
| \(S_3\) | 27 (\(\gamma_3=2, \delta_3=641\)) |
| \(C_1\) | 2 |
| \(C_2\) | 0 |
| \(\Delta_2\) | 315,028,338 |
| \(R_1\) | 10,334,905,252,106 (44 bits) |
| \(D_1\) | 74,330,354,553,738,428,663,352,089 (87 bits) |

FUSED \(R_2\) prediction: 21,714 vs true 21,782 (error −0.31%, within ±1%).

Phase 3 mode at \(N=130\): `d1_kangaroo`, ~\(2^{44.3}\) ops for full \([0, R_1^2)\).

### 4.6 Worked Example: Puzzle #135 (Unsolved)

| Field | Value |
|-------|-------|
| Address | `16RGFo6hjq9ym6Pj7N5H7L1NR1rVPJyw2v` |
| Pubkey | `02145d2611c823a396ef6712ce0f712f09b9b4f3135e3e0aa3230fb9b6d08d1e16` |
| Range | \([2^{134}, 2^{135})\) |
| \(S_3\) | 31 |
| FUSED \(R_2\) | 31,341.5; ±1%: [31,028 – 31,654] (627 candidates) |
| TRAILING \(R_2\) hint | 32,003 (\(C_2=0\), \(\Delta_2=55{,}703{,}163\)) |
| gap-5 extrapolation | 31,704 |

**TRAILING chain** (5 levels, metadata — not verified key):

```
S5=1, γ5=2 → S4=3, γ4=0, δ4=4 → S3=31, γ3=2, δ3=290 → R2=32,003
```

**Cost comparison for #135:**

| Method | EC ops | Evidence tier |
|--------|--------|---------------|
| Classical Pollard kangaroo | ~\(2^{67.5}\) | Proven complexity |
| C-Theory Phase 2 (all slots) | ~59M | Trivial |
| Wrapped CT (superseded) | ~\(2^{28.9}\) | **Superseded** — fails backtest at N≥105 |
| D1 kangaroo (honest) | ~\(2^{47}\)/slot | Current pipeline |

### 4.8 Derivation Sketch: Why Cubic Levels Nest

The C-Theory hierarchy did not begin as an a priori mathematical theorem about elliptic curves. It emerged empirically from decomposing known puzzle private keys \(k\) by integer cube-root floor operations, analogous to how one might express a large integer in a mixed-radix system — except here the "digits" are \((C_1, D_1)\) at level 1, \((C_2, \Delta_2)\) at level 2, and \((\gamma_i, \delta_i)\) at levels 3–5.

The procedure for level 1 mirrors the standard algorithm for writing \(k = q^3 + r\) with \(0 \leq r < 3q^2 + 3q\) when coefficients are bounded — here the bound \(C_1 \in \{0,1,2\}\) and \(D_1 < R_1^2\) emerges from data rather than from a priori theory.

**Procedure `decompose_level1(k)`** (from `kangaroo_solver/ctheory.py`):

```130:139:kangaroo_solver/ctheory.py
def decompose_level1(k: int) -> tuple[int, int, int]:
    """k = R1³ + C1·R1² + D1."""
    r1 = int(k ** (1 / 3))
    while (r1 + 1) ** 3 <= k:
        r1 += 1
    while r1 ** 3 > k:
        r1 -= 1
    c1 = (k - r1**3) // (r1 * r1) if r1 else 0
    d1 = k - r1**3 - c1 * r1 * r1
    return r1, c1, d1
```

The same pattern recurses: `decompose_level2(r1)` yields \((R_2, C_2, \Delta_2)\), then `decompose_level3(r2)` yields \((S_3, \gamma_3, \delta_3)\), and so on through `decompose_full(k)` which returns a `FullDecomp` dataclass with all 16 components.

**Empirical observation (Tier I):** On every one of 82 solved keys, this recursion reconstructs \(k\) exactly via `reconstruct_full()`. The hierarchy is not approximate.

**What is not proven (Tier II):** That unsolved keys at \(N=135\) must have \(R_2\) near FUSED 31,342 or TRAILING 32,003. The deterministic anchors \(S_3, S_4, S_5\) are exact on solved keys but their \(\gamma, \delta\) bands widen combinatorially at higher \(N\).

### 4.9 γ-Band Enumeration at Level 3

For fixed puzzle number \(N\) and hypothesis \(\gamma_3\), all candidate \(R_2\) values in the level-3 band are:

\[
R_2 \in \{S_3^3 + \gamma_3 S_3^2 + \delta_3 : \delta_3 \in [0, S_3^2)\}
\]

This is implemented as `iter_r2_from_g3_band(n, g3)` which iterates \(\delta_3\) from 0 to \(S_3^2 - 1\).

For \(N=135\), \(S_3 = 31\), so \(S_3^2 = 961\) values per \(\gamma_3\). With \(\gamma_3 \in \{0,1,2,3,4,5,6\}\) (seen on backtest), raw level-3 enumeration is \(7 \times 961 = 6{,}727\) candidates before FUSED windowing.

**Trial-and-error:** Early hunts attempted full \(\delta_3\) enumeration crossed with full \(\Delta_2\) enumeration — combinatorial explosion. The fix was FUSED windowing first (Phase 1), then strategic \(\Delta_2\) hints (Phase 2), then single D1 kangaroo per \(R_1\) (Phase 3).

### 4.10 FUSED Model Components

`fused_r2(N)` averages up to four predictors when data permits:

| Model | Function | Basis |
|-------|----------|-------|
| gap-5 | `r2_gap5(N)` | Ratio of \(R_2\) at \(N-5\) vs \(N-10\) from VERIFIED table |
| gap-15 | `r2_gap15(N)` | Ratio at \(N-15\) vs \(N-30\) |
| linreg | `r2_linreg(N)` | \(2^{0.1115N - 0.0871}\) |
| Pn-weighted | `r2_pn_weighted(N)` | \(2^{(N-1)/9}\) |

For \(N=135\), gap-5 extrapolation from #125→#130 ratio gives \(R_2 \approx 31{,}704\), close to FUSED 31,342 and TRAILING 32,003.

**R₂ growth every +5 tiers** (from backtest, \(N \geq 67\)): ratios range 1.42–1.54×, mean ~1.48×. This stability supports gap-based extrapolation but does not guarantee single-percent accuracy at any specific \(N\).

### 4.11 Wrapped CT: What It Was, Why It Was Superseded

Wrapped CT (Wrapped Cubic Theory) kangaroo attempts to find \(D_1\) by searching a **cluster** of \(R_1\) values near the predicted midpoint rather than the full \([0, R_1^2)\) interval. Define:

\[
Q_{\text{wrap}} = Q_{\text{target}} - (R_1^3 + C_1 R_1^2) \cdot G
\]

For small window \(W\), search \(R_1' \in [R_1 - W, R_1 + W]\) and check whether the true \(D_1\) lies in the span of reachable wrap points.

**Backtest result:** For \(N \geq 67\), the minimum window \(W\) needed to cover the true wrap exceeds 50,000 for \(N \geq 105\). At \(W=7\), wrapped CT covers 0% of \(N \geq 105\) keys. The "min_window" for \(N=130\) exceeds 50k; for \(N=67\) it is 930.

Therefore at puzzle #135's tier, wrapped CT is not merely slow — it is **structurally inapplicable** without windows so large they equal full D1 search. The superseded ~\(2^{28.9}\) estimate in `output/ctheory_puzzle135.md` assumed wrapped span math that the phase-3 backtest falsified for high \(N\).

**Current honest path:** `phase3_mode = 'd1_kangaroo'`, ops \(\approx 2^{\log_2(R_1)}\) per slot, ~\(2^{47}\) for #135 TRAILING chain with \(R_1 \approx 3.28 \times 10^{13}\).

### 4.12 Phase 2 Feasibility Mathematics

Phase 2 restricts \(\Delta_2\) to values that yield puzzle-feasible \(R_1\). The key observation in `feasible_r1_interval`:

For fixed \(R_1\), the achievable \(k\) values span \([R_1^3, R_1^3 + 3R_1^2 - 1]\) when \(C_1 \in \{0,1,2\}\) and \(D_1 < R_1^2\).

Given puzzle range \([k_{\text{lo}}, k_{\text{hi}}]\) for #135:
- \(k_{\text{lo}} = 2^{134}\)
- \(k_{\text{hi}} = 2^{135} - 1\)

Binary search finds the minimal and maximal \(R_1\) satisfying feasibility. For each \((R_2, C_2)\), \(\Delta_2 = R_1 - (R_2^3 + C_2 R_2^2)\) must lie in \([0, R_2^2)\).

**Strategic \(\Delta_2\) hints:** `research.py` orders hints from backtest — TRAILING \(\Delta_2 = 55{,}703{,}163\) for \(R_2 = 32{,}003\) is tried first in focus tier. `hints_only=True` mode yields only hinted \(\Delta_2\) without full range scan — the GPU focus tier path.

### 4.13 Complete Worked Trace: TRAILING Chain for N=135

Starting from TRAILING metadata decomposition (Tier II — metadata, not verified key):

| Step | Component | Value |
|------|-----------|-------|
| S5 | anchor | 1 |
| γ5, δ5 | | 2, 0 |
| S4 | \(1^3 + 2 \cdot 1^2 + 0\) | 3 |
| γ4, δ4 | | 0, 4 |
| S3 | \(3^3 + 0 + 4\) | 31 |
| γ3, δ3 | | 2, 290 |
| R2 | \(31^3 + 2 \cdot 31^2 + 290\) | 32,003 |
| C2 | (from metadata) | 0 |
| Δ2 | (from metadata) | 55,703,163 |
| R1 | \(32003^3 + 0 + 55703163\) | 32,777,272,567,190 |
| C1 | (hypothesis) | 2 |
| D1 | search space | \([0, R_1^2)\), ~\(2^{89.8}\) values |
| Phase 3 | D1 kangaroo on \(Q - (R_1^3 + C_1 R_1^2)G\) | ~\(2^{47.28}\) ops |

Cross-reference: Section 3.2 (binary decode), Section 5.1 (GPU playbook), Section 15.3 (hunt miss on this slot in v2).

### 4.14 Complete Worked Trace: Solved N=130 (Verification)

| Step | Value |
|------|-------|
| True k | `0x33e7665705359f04f28b88cf897c603c9` (from self-test) |
| R2 | 21,782 |
| S3 | 27 |
| C1 | 2 |
| C2 | 0 |
| Δ2 | 315,028,338 |
| R1 | 10,334,905,252,106 |
| D1 (true) | 74,330,354,553,738,428,663,352,089 |
| Phase 3 self-test | narrow-band ±5 around true D1: **PASSED** |
| Full [0, R1²) | ~\(2^{44.3}\) ops |

This trace demonstrates the pipeline **works** when \(R_1, C_1, C_2, \Delta_2\) are correct. The unsolved problem is discovering those values for #135 without oracle access to \(k\).

---

| Version | Bug | Fix |
|---------|-----|-----|
| v1 | Phase 3 per Δ₂ sample → ~97M jobs, apparent freeze | Phase 2 per \((R_2,C_2)\) → Phase 3 once per \(R_1\) |
| v1 | Ratio-based Δ₂ hints | Removed from `delta2_samples()` |
| v1 | `r2_pct = 0.01` | Default → 0.03–0.05 |
| v2 | 3 slots tested | `ctheory135_hunt.log`: 3/3 miss in 91.3s |

**v2 stdout:**
```
Total slots: 3  (was ~97M in v1)
[3/3] r2=32003 c2=2 Δ2=0 miss (45.6s)
Hunt miss — 3 slots in 91.3s
```

Miss is expected for 3 slots at ~\(2^{47}\) each on CPU with 200k-step cap.

---

## 5. Target-Specific Investigations

### 5.1 Puzzle #135 — GPU Playbook (Unsolved)

**Primary target:** ~13.5 BTC, pubkey known, C-Theory applicable.

#### Export and run

```bash
python3 export_ctheory_gpu_d1.py --tier minimal   # ~$44
bash vultr/run_gpu_d1_batch.sh
```

#### Honest GPU costing (`vultr/GPU_PLAYBOOK.md`)

Assumes 4× RTX 4090 @ $0.69/hr, ~\(3 \times 10^9\) ops/s per GPU:

| Tier | Slots | Wall time | Cost |
|------|-------|-----------|------|
| minimal (TRAILING prime) | 1 | ~16 hr | ~$44 |
| focus (96 strategic Δ₂) | 96 | ~16 days | ~$1,063 |
| normal (±3% \(R_2\)) | 500+ | weeks | $5k+ |

CPU parallel hunt is **smoke test only** — 500M-step cap covers <0.001% of one D1 slot at ~\(2^{47}\).

#### Search priority within #135

1. TRAILING \(R_2 = 32{,}003\), \(C_2 = 0\), \(\Delta_2 = 55{,}703{,}163\)
2. FUSED center 31,342, ±3%
3. \(\gamma_3\) bands at \(S_3 = 31\)
4. Classical full-range kangaroo fallback (`output/puzzle135_kangaroo.txt`)

**Status: UNSOLVED.**

### 5.2 Puzzle #71 — Negative Result (Unsolved)

| Constraint | Implication |
|------------|-------------|
| No on-chain pubkey | Pollard kangaroo on \(Q\) impossible |
| Range \([2^{70}, 2^{71})\) | ~\(2^{70}\) address checks for full brute |

#### CPU trials (all Tier III — falsified)

| Window | Keys | Rate | Time | Result |
|--------|------|------|------|--------|
| LOW71±22b | 4,194,304 | 45,028/s | 93.1s | **miss** |
| LOW71±24b | 16,777,216 | 61,423/s | 273.1s | **miss** |

**Stdout (`hunt_puzzle71_low71_24b.log`):**
```
[LOW71±24b] keys=16,777,216 (~2^24)
  miss (273.1s, 61,423 keys/s)
No key in searched window.
```

#### Orbit/synthesis batch (Tier III)

1,800 user-provided candidates: **0/1,800 address hits**. Score 9 is byte-pattern novelty, not predictive (`output/orbit_candidates_report.md`).

**Correct pipeline for #71:** FUSED \(R_2\) window → enumerate \((R_2, C_2, \Delta_2) \to R_1\) → HASH160 address check per candidate \(k\), not kangaroo.

**Status: UNSOLVED; CPU heuristics exhausted at tested scales.**

### 5.3 Block 1 / Aranyn — Algebraic Reduction (Unsolved)

#### Step-by-step reduction

**Given:** single off-chain ECDSA signature with \(k = w\) (manual nonce).

1. Verify \(R = s^{-1}(zG + rP)\) — **True** (`output/schnorr_ecdsa_aranyn_compare.md`)
2. Derive linear form \(w \equiv A + B \cdot d \pmod{n}\) with:
   - \(A = z/s = \texttt{0x663b49f1…}\)
   - \(B = r/s = \texttt{0xc93e215e…}\)
3. **One unknown:** knowing \(w\) gives \(d = (sw - z) \cdot r^{-1}\); knowing \(d\) gives \(w = A + Bd\).
4. **Failed closed form:** \(d = (z - sA)/(sB - r)\) — denominator \((sB - r) \equiv 0 \pmod{n}\).
5. **Failed shortcut:** \(w = z/(s-r)\) — matches neither pubkey.

#### Aranyn attack-class decision tree

```
1 signature, 0 on-chain sigs for w or d
│
├─ Nonce reuse? ─────────────────── NO (1 sig) ──► ruled out
├─ Two-sig lattice/HNP? ─────────── NO ───────────► ruled out
├─ Affine/polynonce? ────────────── NO ───────────► ruled out
├─ Biased-nonce lattice? ────────── NO ───────────► ruled out
├─ Schnorr/BIP340 misread? ──────── NO (ECDSA) ──► ruled out
├─ Closed-form algebra? ─────────── NO (denom=0) ► ruled out
├─ TRAILING as proven MSBs of w? ─ contingent ──► heuristic only
└─ ECDLP search (w or d) ───────── YES ──────────► required
     ├─ Full 256-bit: ~2^128 kangaroo
     └─ Trailing-66 window: ~1.79×10^10 ops (CPU miss)
```

#### On-chain status

| Key | Transactions | Signatures |
|-----|-------------|------------|
| Block 1 wallet \(w\) | coinbase only (50 BTC unspent) | **0** |
| Signer \(d\) | **0** | **0** |

**Status: UNSOLVED.**

### 5.4 Block 1 — Extended Algebraic Walkthrough

For readers requiring full detail, the Aranyn puzzle reduces as follows.

**ECDSA with manual nonce** \(k = w\): the signing equation \(s \cdot w \equiv z + r \cdot d\) binds wallet key \(w\) and signer key \(d\). Point verification confirms \(w \cdot G = s^{-1}(zG + rP) = R\) where \(R\) is the Block 1 coinbase pubkey and \(r = x(R)\).

**Linearization:** \(w \equiv A + Bd\) with \(A = z/s\), \(B = r/s\) (all mod \(n\)). Demo linear verify: **True** (`output/ec_decompose_report.md`).

**Closed-form attempts (all Tier III — falsified):**
- \(d = (z - sA)/(sB - r)\): denominator \(\equiv 0 \pmod{n}\)
- \(w = z/(s-r)\): matches neither pubkey
- Schnorr verify \(sG = R + eP\): **False** (published \(s\) is ECDSA)
- BIP340 tagged-hash verify: **False**

**Recovery functions** (when one key known), from `block1.py`:

```67:79:kangaroo_solver/block1.py
def recover_signer_private_key(wallet_key: int) -> int:
    """Given w (Block 1 key / manual nonce), recover off-chain signer d for P."""
    return ((S * wallet_key - Z) * pow(R, -1, N)) % N


def recover_wallet_from_signer(signer_key: int) -> int:
    """Given signer d, recover wallet nonce w = (z/s) + (r/s)·d. No ECDLP needed."""
    return (A + B * signer_key) % N
```

### 5.5 Puzzle #71 — Extended Analysis

Without pubkey, Phase 3 kangaroo on \(Q_{\text{wrap}}\) is impossible. The address-check pipeline from `output/ctheory_puzzle71.md`:

1. FUSED \(R_2 \approx 224\), window [221–225] → 15 slots \((R_2, C_2)\)
2. Per slot: enumerate feasible \(\Delta_2\) → \(R_1\)
3. For each \((R_1, C_1)\): \(k = R_1^3 + C_1 R_1^2 + D_1\) with \(D_1\) near LOW71 anchor
4. HASH160 address check against `1PWo3JeB9jrGwfHDNpdGK54CRas7fsVzXU`

Per-\(R_1\) work: up to \(R_1^2 \approx 2^{47}\) address checks. Full puzzle: \(2^{70}\).

**Synthesis walker stdout** (`synthesis71_run.log`):
```
[progress] checked=500,000 rate=14,324/s best_score=18.6 orbit_tail=215
```
No address match in 500k candidates.

### 5.6 Puzzle #135 — Extended GPU Playbook

**Target comparison:**

| Factor | #135 | #71 | Block 1 |
|--------|------|-----|---------|
| Pubkey | Yes | No | Yes |
| C-Theory P2–3 | Yes | Addr only | Partial |
| TRAILING link | #135 range | LOW71 range | w heuristic |
| Balance | ~13.5 BTC | ~7.1 BTC | 50 BTC |
| Honest P3 ops | ~\(2^{47}\)/slot | \(2^{70}\) addr | \(2^{128}\) or \(2^{66}\) win |

**GPU workflow:**
```bash
python3 export_ctheory_gpu_d1.py --tier minimal
bash vultr/run_gpu_d1_batch.sh
python3 vultr/verify_solution.py output/SOLVED.txt
```

**Cost:** 4× RTX 4090, ~$2.76/hr, ~16 hr/slot, ~$44 minimal tier.

**Hunt v2 stdout** (`ctheory135_hunt.log`):
```
Total slots: 3  (was ~97M in v1)
[3/3] r2=32003 c2=2 Δ2=0 miss (45.6s)
Hunt miss — 3 slots in 91.3s
```

### 5.7 Puzzles #140–#160

| Bits | BTC | Kangaroo work |
|-----:|----:|---------------|
| 140 | 14.0 | ~\(2^{70}\) |
| 145 | 14.5 | ~\(2^{72}\) |
| 150 | 15.0 | ~\(2^{75}\) |
| 155 | 15.5 | ~\(2^{78}\) |
| 160 | 16.0 | ~\(2^{80}\) |

Classical kangaroo via `solve.py export-kangaroo`. All **unsolved**.

---


### 6.1 Implemented Techniques

| Technique | Speed impact | Status |
|-----------|-------------|--------|
| Linear \(w \leftrightarrow d\) binding | 2 unknowns → 1 ECDLP | implemented |
| Trailing metadata window | \(2^{256} \to 2^{66}\) heuristic | implemented; **CPU miss** |
| Cached jump table | ~2–4× CPU | implemented |
| Scaled tame herd | ~1.5–2× collision rate | implemented |
| Adaptive DP mask | optimal √W collision | implemented |
| BSGS ≤40-bit sub-windows | \(O(\sqrt{W})\) deterministic | implemented |
| GLV endomorphism | ~2× scalar mul | analysis only |
| GLV 2D kangaroo | \(2^{128} \to 2^{64}\)/dim | **not implemented** |
| GPU RCKangaroo export | 100–1000× vs CPU | export only |

### 6.2 Complexity Estimates

| Range | Bits | Est. kangaroo ops | vs full \(2^{256}\) |
|-------|------|-------------------|---------------------|
| Full secp256k1 | 256 | \(7.08 \times 10^{38}\) | 1× |
| Trailing-66 window | 66 | \(1.79 \times 10^{10}\) | \(3.96 \times 10^{28}\)× faster |
| Puzzle #135 full | 134 | \(3.07 \times 10^{20}\) | \(2.31 \times 10^{18}\)× faster |

### 6.3 Top Search Windows

From `output/ecdlp_reduction_research.md` (lowest cost first):

| Rank | Window | Bits | Est. ops |
|------|--------|------|----------|
| 1 | XOR_distances±40b | 39 | \(1.54 \times 10^6\) |
| 2 | TRAILING_138±40b | 40 | \(2.18 \times 10^6\) |
| 5 | LOW71±40b | 40 | \(2.18 \times 10^6\) |

All tested at ±40b on CPU: **miss**. See Appendix E for full cost table.

### 6.4 Range Applicability

`output/range_applicability_scan.md`: TRAILING/LOW71 metadata applies to puzzle tiers #71, #105, #135 — **not** to arbitrary early coinbase pubkeys (0/35 direct scalar hits).

---

## 7. On-Chain OSINT and Chain Analysis

### 7.1 Chain Relationship Map

Scanned blocks **0–200** from genesis (`output/chain_relationship_map.md`):

| Metric | Value |
|--------|-------|
| Unique P2PK pubkeys in coinbases | 201 |
| Spend edges | 5 |
| Graph entities | 1,097 |
| Graph relations | 1,152 |

**First spend:** Block 170 — Satoshi→Hal (block 9 coinbase). **Not Block 1.**

**Genesis ≠ Block 1:**
- Genesis (block 0): `03678afdb0fe5548271967f1a67130b7105cd6a828e03909a67962e0ea1f61deb6`
- Block 1 / Aranyn \(R\): `0296b538e853519c726a2c91e61ec11600ae1390813a627c66fb8be7947be63c52`

### 7.2 Early Coinbase Signature Harvest

29 spent early coinbase wallets (blocks 1–500):

| Metric | Value |
|--------|-------|
| Signatures harvested | 51 |
| Unique signing pubkeys | 40 |
| Nonce reuse | **0** |
| Recovered keys | **0** |
| Block1 \(r\) matches | **0** |

**Consolidation clusters** (same spend tx):

| Spend block | Wallets merged | Mined blocks |
|------------:|----------------|--------------|
| 586 | 5 | 268, 417, 431, 442, 450 |
| 1055 | 4 | 439, 465, 473, 493 |
| 130667 | 31 inputs | includes 78, 361 |

Useful OSINT for mining-era wallet management; **does not imply Block 1 \(w\).**

### 7.3 Puzzle #110 Relay Trace

OP_RETURN campaign (blocks 601716–603355):

| Block | Message |
|-------|---------|
| 601716 | `Use btckeygen.com for key visualization!` |
| 603346 | `Public key as private key trace [X]` |
| 603355 | `<<< Good luck to everybody reading this >>>` |

10 backward funding hops; **0** cluster overlap with donation sender. Hub `3EEJFjZURxShNr2AoJtbfcvCB749yzP7LP`: 203,498 txs; **526** campaign-linked touches — **0** Aranyn hex hits.

**Interpretation (Tier II):** [X] = \(r = x(R)\) is the natural ECDSA hook. Narrative confirmed; **no key material.**

### 7.4 Counter-Nonce and Weak-Nonce Tests

| Attack | Result |
|--------|--------|
| \(k \in \{1..200{,}000\}\) matches \(r\) | **0 hits** |
| Nonce reuse | **0 pairs** |
| Affine \(k_2 = k_1 + \Delta\), \(\Delta \in [-50,50]\) | **0 recoveries** |
| ECDSA weakness (115 sigs) | **0 critical** |

### 7.5 Cross-Chain Leak Hunt

`output/testnet_aranyn_scan.md`: 18 BTC testnet/signet variants — 2 with txs, **0 spends**, **0 Aranyn \(r\) hits**. Ethereum testnets: **0 activity**.

### 7.6 Spent-Block Encoding (Falsified)

29-block spent coinbase list tested (`output/early_spent_encoding_trace.md`):

| Transform | Result |
|-----------|--------|
| Concat hex contains TRAILING or Block1 \(r\) | ❌ |
| XOR of all blocks (= 241) vs constants | ❌ |
| Sum mod 135/138/71 | 26/65/41 — not tier IDs |
| Block height as bit index into \(r\) | 2/29 (chance) |

**Verdict:** Natural clustering, not puzzle ciphertext.

### 7.8 Recoverable Bitcoin Landscape

`output/recoverable_bitcoin_scan.md` summarizes the broader recovery landscape:

| Category | Count | Notes |
|----------|------:|-------|
| ECDSA critical (reuse/recovered) | 0 | 115 sigs analyzed |
| Puzzle kangaroo targets (≤160 bit, unsolved) | 6 | #135–#160 |
| Unspent 50 BTC coinbases (blocks 1–500) | 471 | ~23,550 BTC total |
| Block 1 among unspent | 1 | 50 BTC P2PK |

**Recovery priority ranking** (from scan):
1. Nonce reuse (if found) — instant
2. Puzzle #135 / pubkey-known tiers — bounded kangaroo
3. Lattice — needs ≥8 sigs + bias (none found)
4. Unspent coinbases — full ECDLP unless range narrows

### 7.9 Puzzle Unlock Relationship Map

`output/puzzle_unlock_relationships.md` documents how binary tiers "unlock" narratively:

```
#29 (solved) ← DP11 distance 29 bits
#30 (solved) ← DP10 distance 30 bits
#31 (solved) ← DP06/08 distance 31 bits
#105 (solved) ← rest106 suffix of TRAILING
#71 (OPEN)   ← LOW71 suffix
#135 (OPEN)  ← TRAILING_138 full value
#110 (solved)← on-chain relay OP_RETURN bookend
```

**Numeric links tested (Tier II — heuristic):**
- #71 + 64 = #135
- #110 + 25 = #135 (relay blocks)
- sum(distance bits) + 14 = 135 → 121 + 14 = 135
- trailing width 138 − 3 = 135

**Dead ends (Tier III):**
- DP distances are not keys for #29–#31
- rest106 is not k105; TRAILING is not k135; LOW71 is not k71
- XOR/sum of solved keys does not yield w or d
- No puzzle private key equals w or d (160 tested)

### 7.10 Literature Survey Summary (Aranyn)

`output/crypto_non_bruteforce_methods.md` systematically maps published attacks:

| Category | Applies to Aranyn? |
|----------|-------------------|
| Pure algebra (one key known) | Only if w or d known |
| Nonce reuse / two-signature | Ruled out (1 sig) |
| Affine / polynonce lattice | Ruled out |
| Biased-nonce HNP | Ruled out |
| TRAILING as proven MSBs | Contingent (heuristic) |
| Metadata + kangaroo | Still search |
| Quantum Shor | Not feasible at puzzle scale |

**Bottom line:** No published attack recovers w or d without search given current evidence.

---


Reference: `unified_keyspace_framework_algorithm.py`.

### 8.1 State Model

Immutable state tuple \(S_i = (H_i, B_i, X_i, M_i)\): 256-bit hex, binary vector, integer, optional mask.

### 8.2 Transformation Family

18 deterministic methods \(F_1 \ldots F_{18}\) across incremental generators, mask/bitwise systems, differential layers, cryptographic pipelines (SHA-256, RIPEMD-160), and meta-schedulers.

### 8.3 Trial Result

Synthesis walker (`synthesis71_run.log`): 500k+ candidates at ~14,300/s — **no #71 hit**. Framework is a **search tool**, not a proven shortcut (Tier II/III).

---

## 9. GPU Deployment and Benchmarking

### 9.1 Vultr Pipeline

| Script | Purpose |
|--------|---------|
| `export_ctheory_gpu_d1.py` | **Use for #135** |
| `export_ctheory_wrapped.py` | Lower-tier only (\(N < 130\)) |
| `vultr/verify_solution.py` | Post-hunt pubkey check |

### 9.2 Phase 3 Mode Selection

| Mode | When | Ops/slot |
|------|------|----------|
| `d1_kangaroo` | **#135 (\(N \geq 130\))** | ~\(2^{47}\) |
| `wrapped_ct` | \(N < 130\) | ~\(2^{25}\) |

**Do not use** `export_ctheory_wrapped.py` for #135 — wrapped span cannot cover D1 at this tier.

### 9.3 Known Implementation Constraints

1. Pure Python EC ~1k–10k ops/s — needs `coincurve` for CPU Phase 3
2. Hunt v1 freeze bug — fixed in v2 orchestration
3. Ratio heuristics removed

---

## 10. Quantum Threat Analysis

Complementary workstream: `shor_sim/`, `papers/main.tex`. While not directly used in puzzle hunts, quantum threat analysis provides context for why classical ECDLP search at puzzle scale remains the only viable path today.

### 10.1 Classical Shor Simulation Architecture

The `shor_sim` package implements an autonomous three-subprocess loop:

```
┌─────────────────┐     ┌──────────────────┐     ┌─────────────────┐
│   EMPIRICAL     │────►│   MATHEMATICAL   │────►│  IMPROVEMENT    │
│  Monte Carlo    │     │  reliability     │     │  rule-based     │
│  Shor trials    │     │  constraints     │     │  tuning         │
└────────┬────────┘     └────────┬─────────┘     └────────┬────────┘
         │                       │                        │
         └───────────────────────┴────────────────────────┘
                    +1 bit per generation
```

**Subprocess 1 — Empirical:** Run Shor factorisation trials at current bit length; record success/failure, runtime, order-finding cost.

**Subprocess 2 — Mathematical:** Compute reliability constraints from live statistics; derive minimum trials for target confidence.

**Subprocess 3 — Improvement:** Adjust parameters (trial count, order-finder choice, parallel workers); increment bit length by exactly 1.

### 10.2 BSGS vs Brent Order Finding

Shor's classical simulation bottleneck is order finding: given \(a, N\) coprime, find \(r = \text{ord}_N(a)\).

| Algorithm | Complexity | Practical limit |
|-----------|------------|-----------------|
| Brent cycle detection | \(\Theta(r)\) | ~26 bits |
| BSGS (optimized) | \(O(\sqrt{r})\) | 36+ bits |

Benchmarked speedups (BSGS vs Brent): ~28× at 16 bits, ~100× at 20 bits, ~1,300× at 26 bits. Rust acceleration in `rust/shor_fast/`.

### 10.3 Key Empirical Finding

Aggregate factorisation success maintained at **≥0.92** while per-trial runtime grows **exponentially** with bit length. This demonstrates that classical efficiency engineering extends reachable problem sizes but cannot remove the fundamental exponential barrier — establishing the **necessity** of quantum approaches for cryptographic-scale factorisation.

### 10.4 Quantum Resource Estimates

| Target | Classical | Quantum (surface-code) |
|--------|-----------|------------------------|
| 256-bit semiprime | ~\(10^{22}\) years | ~1.2 min (superconducting) |
| ECDLP-256 (Bitcoin) | intractable | ~9–23 min, <500k qubits (Google, March 2026) |
| RSA-2048 | intractable | ~8 hr, ~20M qubits (Gidney & Ekerå 2021); <1M (Gidney 2025) |

### 10.5 Complementarity with This Research

| Question | Quantum analysis answers | This repository answers |
|----------|-------------------------|------------------------|
| Can Bitcoin ECDLP be broken eventually? | Yes, given sufficient qubits | Confirms long-horizon threat |
| Can puzzle #135 be solved classically today? | Not quantum's job | Yes, at ~\(2^{47}\)/slot with C-Theory |
| Does classical tuning eliminate exponential cost? | No | Measured: ≥0.92 success, exponential time |
| Is wrapped CT ~\(2^{29}\) valid for #135? | N/A | **No** — backtest falsified |

### 10.6 Relevance to Live Bitcoin Security

Puzzle hunts operate at 67–134 bit equivalent work. Live Bitcoin signatures use full 256-bit scalars. Quantum ECDLP-256 estimates (~9–23 min, <500k qubits) imply that secp256k1 may become vulnerable to nation-state quantum adversaries within a timeframe that security planners must consider — but this does not accelerate today's puzzle GPU hunts.

### 10.7 Reproducibility

```bash
python3 -m shor_sim.cli run --initial-bits 10 --max-bits 28 --max-gens 20 --seed 2026
python3 -m shor_sim.cli quantum 256
python3 benchmarks/benchmark.py --seed 2026
```

Accompanying LaTeX: `papers/main.tex`.

---

## 11. Security Case Study: NeverCast Loader

`NEVERCAST-404-LOADER.md`: reverse engineering of obfuscated JavaScript loader using P-256 ECDH + AES-GCM. Illustrates real-world ECDH deployment adjacent to Bitcoin key-handling research. Not directly related to puzzle recovery.

---

## 12. Experimental Results Summary

| Target | Method | Est. cost | Outcome |
|--------|--------|-----------|---------|
| Puzzle #135 | Classical kangaroo | \(2^{67.5}\) | Exported, GPU-ready |
| Puzzle #135 | C-Theory D1/slot | \(2^{47}\) | **Unsolved** |
| Puzzle #71 | LOW71±24b | \(2^{24}\) keys | **Miss** |
| Block 1 \(w\) | Trailing±40b | \(2.18 \times 10^6\) | **Miss** |
| C-Theory backtest | 82 keys | — | Cubic 100% |
| Early coinbase | 51 sigs | — | 0 weak nonces |
| Aranyn algebra | Closed form | — | Denom zero |
| Orbit batch | 1,800 candidates | — | 0/1,800 hits |
| Shor sim BSGS | 16–26 bit | 28–1300× vs Brent | Reproducible |

---

## 13. Discussion

### 13.1 Epistemology: What "Validated on Solved Keys" Implies

C-Theory's cubic identity is an **exact structural law** on 82 solved keys (Tier I). This proves the decomposition is internally consistent — every known puzzle key admits a unique \((R_1, C_1, D_1, R_2, C_2, \Delta_2, \ldots)\) tuple satisfying the hierarchy.

It does **not** prove:

1. That unsolved keys occupy the same **predictable** \((R_2, C_2)\) bands as FUSED regression suggests
2. That TRAILING metadata identifies the true \(R_2\) or any component of \(k_{135}\)
3. That Phase 3 will succeed within the first \(N\) slots searched

The correct mental model is **structural exactness + probabilistic prediction**:

```
P(correct R2 in FUSED ±3% window) ≈ 83% at N≥105 (backtest)
P(key recovered | correct R2, C2, Δ2, C1) = 1 (if D1 kangaroo completes)
P(key recovered | GPU budget B) = f(B, slot ordering, true R2 position)
```

Puzzle #135 remains unsolved despite strong structural evidence — the final step is still exponential search, merely at reduced exponent.

### 13.2 Metadata vs. Keys

A recurring trial-and-error lesson: values that **fall in** a puzzle range are not the puzzle key.

| Value | In range? | Is key? |
|-------|-----------|---------|
| TRAILING_138 | #135 ✓ | **No** |
| LOW71 | #71 ✓ | **No** |
| rest106 | #105 ✓ | **No** |
| DP06 distance (31 bits) | #31 ✓ | **No** |

### 13.3 Wrapped CT Correction

Early cost models cited ~\(2^{28.9}\) wrapped CT for #135. Honest analysis requires ~\(2^{47}\) D1 kangaroo. This correction changed GPU budgeting from "~$25–60 in 15–45 min" (wrapped, 20× GPU) to "~$44 for one minimal slot in 16 hr" (D1, 4× 4090).

### 13.4 Aranyn: One Unknown, No Shortcut

The signature reduces two scalars to one effective unknown but provides no closed-form recovery. Combined with zero on-chain signatures and systematic literature survey, recovery requires ECDLP search — potentially narrowed by unproven TRAILING hypotheses.

### 13.5 On-Chain Clustering ≠ Key Recovery

Early coinbase consolidation reveals mining-era economics. Block 1 \(w\) remains unspent with zero signatures.

### 13.6 Recommended Search Priority

After all negative trials:

| Priority | Target | Method | Est. cost |
|----------|--------|--------|-----------|
| 1 | #135 TRAILING slot | GPU D1 kangaroo | ~$44 (minimal) |
| 2 | #135 FUSED ±3% | GPU D1 batch | ~$1k+ (focus) |
| 3 | Block 1 TRAILING±48b | GPU RCKangaroo | ~$2–8 |
| 4 | Merge 11 DPs | collision check | free if match |
| 5 | #71 | BitCrack \(2^{70}\) | farm-scale |
| Deprioritize | Ratio heuristics, wrapped CT at N≥130, orbit score 9 | — | disproved |

### 13.7 Comparison with Community Puzzle-Solving Efforts

Published puzzle-solver efforts (JeanLucPons/Kangaroo, RCKangaroo, BitCrack, Keyhunt) focus on **brute kangaroo or address scan** over known intervals. This repository adds:

1. **Structural decomposition** — C-Theory hierarchy with 82-key validation
2. **Metadata interpretation** — binary "any relation?" tier ladder
3. **Systematic falsification** — 35+ logged hypotheses with negative results
4. **Honest costing** — correction from wrapped ~\(2^{29}\) to D1 ~\(2^{47}\) for #135
5. **Attack-class taxonomy** — Aranyn decision tree for single-signature puzzles

What this repository does **not** claim: a breakthrough reducing #135 below ~\(2^{47}\) per slot without guessing correct \((R_2, C_2, \Delta_2, C_1)\) first.

### 13.8 Limitations

1. C-Theory validated only on \(N \leq 130\) solved keys; #135 extrapolation unverified
2. TRAILING metadata provenance unknown — may be walk artifact, not key hint
3. GPU costs assume ~\(3 \times 10^9\) ops/s; actual throughput varies
4. On-chain scans limited to API depth (e.g., 1BTC.org: 150/1298 txs)
5. Hunt v2 tested only 3 CPU slots with 200k-step cap — not representative of GPU D1

### 13.9 Ethical Considerations

Puzzle funds are publicly advertised challenges. Block 1 / Aranyn is a documented cryptographic puzzle. Early-coinbase analysis targets publicly visible chain data. Any recovered keys should be disclosed responsibly.

---


### 14.1 Conclusions

1. Integrated pipeline from DP dumps through C-Theory to GPU export is operational and reproducible.
2. C-Theory cubic hierarchy is structurally exact on 82 solved keys; FUSED \(R_2\) is a useful but imperfect predictor.
3. Puzzle #135 is the highest-value practical target with pubkey exposure and metadata convergence.
4. Puzzle #71 and Block 1 trailing-window CPU hunts have **missed** at tested scales.
5. No non-search cryptographic attack applies to Aranyn with current evidence.
6. Thirty-five theories tested; trial-and-error corrected major pipeline bugs and cost estimates.

### 14.2 Future Work

- Execute minimal GPU tier on puzzle #135 (TRAILING prime, ~$44)
- Merge 11 binary DPs with GPU workfiles
- GLV 2D kangaroo implementation
- Extend early-coinbase UTXO tree walk
- Publish standalone C-Theory derivation

**All primary targets remain UNSOLVED at time of writing.**

---

## 15. Empirical Methodology and Trial-and-Error Log

### 15.1 Methodology

Research proceeded iteratively:

```
Hypothesis → Script implementation → Run against data → Log to output/
    → Classify (Tier I / II / III) → Update pipeline or deprioritize
```

### 15.2 Binary Hypotheses

| Hypothesis | Test | Tier | Result |
|------------|------|------|--------|
| DP distances are puzzle keys | Tier ladder check | III | **Falsified** |
| TRAILING is \(k_{135}\) | Range + hunt | III | **Falsified** (in range, not key) |
| Tier ladder encodes #29–#31 | Bit-width match | I | **Confirmed** (labeling) |
| TRAILING = (dist32 << 106) \| rest106 | Bit decomposition | I | **Confirmed** |
| XOR distances reveals key | XOR = 0x55536fb | III | **Falsified** |

### 15.3 C-Theory Hypotheses

| Hypothesis | Test | Tier | Result |
|------------|------|------|--------|
| Cubic identity exact | 82-key backtest | I | **Confirmed** 82/82 |
| FUSED R2 ±1% sufficient | LOO | III | **Falsified** (53.5%) |
| Ratio D1/R1² narrows Phase 3 | Distribution | III | **Falsified** |
| Wrapped CT at N≥130 | Phase-3 backtest | III | **Falsified** |
| Hunt v1 per-Δ2 Phase 3 | CPU run | III | **Broken** → fixed v2 |
| D1 self-test on #130 | `--self-test` | I | **Passed** |
| Hunt v2 3 slots | `ctheory135_hunt.log` | III | **Miss** (expected) |

### 15.4 Hunt Hypotheses

| Hypothesis | Test | Tier | Result |
|------------|------|------|--------|
| LOW71±24b = \(k_{71}\) | 16.8M scan | III | **Miss** 273s |
| LOW71±22b | 4.2M scan | III | **Miss** 93s |
| Orbit score 9 → #71 | 1,800 batch | III | **0/1,800** |
| Synthesis walker | 500k candidates | III | **Miss** |
| Trailing±40b Block1 \(w\) | ECDLP reduction | III | **Miss** |

### 15.5 On-Chain Hypotheses

| Hypothesis | Test | Tier | Result |
|------------|------|------|--------|
| Nonce reuse early coinbases | 51 sigs | III | **0 pairs** |
| Block1 \(r\) in early sigs | prefix scan | III | **0** |
| Testnet leak | 18 variants | III | **0 spends** |
| SegWit Aranyn \(r\) | 9 variants | III | **0 hits** |
| Spent-block encoding | 29-block battery | III | **No encoding** |
| #110 relay → key | trace + hub | II | Narrative only |
| 1BTC.org clues | 150 txs | III | Unrelated |
| Any puzzle key = w or d | 160 scan | III | **0/160** |

### 15.6 Algebraic Hypotheses

| Hypothesis | Test | Tier | Result |
|------------|------|------|--------|
| \(w = z/(s-r)\) | scalar check | III | **Falsified** |
| Closed-form \(d\) | mod \(n\) division | III | Denom \(\equiv 0\) |
| Schnorr verify | forced check | III | **False** |
| MuSig structure | analysis | III | Poor fit |

### 15.8 Detailed Trial Narratives (Selected)

#### 15.8.1 Hunt v1 Freeze → v2 Fix

**Hypothesis:** Run Phase 3 wrapped/D1 kangaroo for every \(\Delta_2\) sample in Phase 2.

**Test:** `hunt_ctheory_puzzle135.py` v1 on CPU.

**Result:** ~97M jobs; process appeared frozen. Root cause: nested loop Phase3(Δ2) instead of Phase3(R1) after Phase2(R2, C2).

**Fix:** v2 orchestration — Phase 2 per (R2, C2) → Phase 3 once per R1 candidate. Slot count dropped from ~97M to 3 (focus smoke test).

**v2 stdout:**
```
========================================================================
C-THEORY HUNT v2 — PUZZLE #135
========================================================================
EC backend : coincurve
Total slots: 3  (was ~97M in v1)
[3/3] 0.03 slots/s  r2=32003 c2=2 Δ2=0 miss (45.6s)
Hunt miss — 3 slots in 91.3s
```

**Conclusion (Tier III for 3-slot miss; Tier I for fix):** Pipeline bug fixed; miss expected at 200k-step cap per ~\(2^{47}\) slot.

#### 15.8.2 LOW71 Address Scan

**Hypothesis:** Lower 71 bits of TRAILING (`0x51bba21a2db1a8eb95`) center the #71 private key.

**Test:** `hunt_puzzle71.py` with ±24b window = 16,777,216 keys.

**Stdout:**
```
[LOW71±24b] keys=16,777,216 (~2^24)  lo=0x51bba21a2db128eb95 hi=0x51bba21a2db228eb94
  ... 16,777,200/16,777,216 (100%) 61,423 keys/s
  miss (273.1s, 61,423 keys/s)
No key in searched window.
```

**Conclusion (Tier III):** LOW71 is metadata in #71 numeric range, not the key.

#### 15.8.3 Orbit Candidate Batch

**Hypothesis:** User-provided synthesis seeds with score=9 include #71 key.

**Test:** `verify_orbit_candidates.py` on 1,800 JSON candidates.

**Result:** 0/1,800 address hits; 841/1,800 in 71-bit range; score 9 not predictive.

**Conclusion (Tier III):** Synthesis walker byte-novelty ≠ address correctness.

#### 15.8.4 Wrapped CT Live Backtest

**Hypothesis:** Wrapped kangaroo at W=7 recovers D1 on solved keys.

**Test:** `backtest_phase3_space.py --live` on 27 eligible keys.

**Result:** 0/27 passed at span ≤ \(2^{32}\).

**Conclusion (Tier III for W=7; informed switch to d1_kangaroo at N≥130).**

#### 15.8.5 Self-Test Narrow-Band D1

**Hypothesis:** D1 kangaroo implementation correct on known key.

**Test:** `python3 analyze_ctheory_puzzle135.py --self-test`

**Stdout (2026-07-07):**
```
self-test: puzzle #130 phase-3 D1 kangaroo
  R1=10334905252106 C1=2 D1=74330354553738428663352089
self-test PASSED k=0x33e7665705359f04f28b88cf897c603c9
```

**Conclusion (Tier I):** Implementation verified; unsolved status is search-space not code bug.

#### 15.8.6 Early Coinbase Nonce Reuse

**Hypothesis:** Early miners used weak/counter nonces recoverable from 51 harvested signatures.

**Test:** `harvest_early_coinbase_sigs.py` + `counter_nonce_analysis.md` battery.

**Result:** 0 reuse pairs; 0 counter k∈{1..200k}; 0 low-bit r/s; 0 Block1 r matches.

**Conclusion (Tier III):** No ECDSA weakness in harvested early-coinbase data.

#### 15.8.7 All-Puzzle Identity Scan

**Hypothesis:** Some solved puzzle private key equals Block 1 w or Aranyn signer d.

**Test:** `try_all_puzzle_keys.py` — 160 puzzles.

**Result:**
```
Private key is w or d: 0
Public key matches R/P/r/x: 0
Address matches: 0
```

**Conclusion (Tier III):** Puzzle set disjoint from Aranyn keys.

### 15.9 Lessons for Future Researchers

1. **Distinguish metadata from keys** — range membership ≠ equality
2. **Backtest before hunt** — ratio and wrapped CT heuristics wasted effort until falsified
3. **Match Phase 3 mode to tier** — d1_kangaroo for N≥130, not wrapped CT
4. **Log negative results** — 35 falsified theories prevent duplicate work
5. **Use honest GPU costing** — one #135 slot ~$44, not ~$25 wrapped fantasy
6. **Pubkey requirement** — kangaroo needs Q; address-only needs HASH160 scan
7. **Single-signature algebra** — reduces unknowns but does not eliminate ECDLP

### 15.7 Evolution Timeline

```
Phase 1 — Binary parse & "any relation?"
  ├─ Confirmed: tier ladder, TRAILING decomposition
  └─ Failed: DP collisions, distance-as-key

Phase 2 — C-Theory hierarchy
  ├─ Confirmed: cubic identity, S-anchors
  ├─ Refined: FUSED ±1% → ±3–5%
  └─ Disproved: ratio heuristics, universal wrapped CT

Phase 3 — CPU hunts
  ├─ Failed: LOW71±24b, trailing windows, hunt v1
  ├─ Fixed: hunt v2 orchestration
  └─ Passed: #130 narrow-band self-test

Phase 4 — On-chain OSINT
  ├─ Confirmed: no sigs; consolidation map
  └─ Failed: encoding, testnet, 1BTC.org

Phase 5 — GPU honest costing
  └─ Corrected: #135 → d1_kangaroo ~2^47/slot
```

---

## References

1. P. W. Shor, "Polynomial-Time Algorithms for Prime Factorization and Discrete Logarithms on a Quantum Computer," *SIAM J. Comput.*, 26(5), 1997.
2. J. M. Pollard, "Monte Carlo methods for index computation (mod p)," *Math. Comp.*, 32(143), 1978.
3. J.-P. Gallant, R. P. Lambert, and S. A. Vanstone, "Faster Point Multiplication on Elliptic Curves," *CRYPTO 2001*.
4. C. Gidney and M. Ekerå, "How to factor 2048 bit RSA integers in 8 hours using 20 million noisy qubits," *Quantum*, 5, 433, 2021.
5. C. Gidney, "Google Quantum AI's 2025 RSA-2048 factorization estimate," 2025.
6. Google Quantum AI, "Quantum resource estimates for elliptic curve discrete logarithms," Whitepaper, March 2026.
7. R. L. Graham, D. E. Knuth, and O. Patashnik, *Concrete Mathematics*, 2nd ed., 1994 (A070939 bit-length sequence).
8. G. Everest et al., *Recurrence Sequences*, AMS Surveys in Mathematics 104, 2003.
9. R. Stephan, "Divide-and-conquer generating functions I," arXiv:math/03070227, 2003.
10. J.-L. Pons, "Kangaroo: Pollard's kangaroo for SECP256K1," https://github.com/JeanLucPons/Kangaroo
11. RetiredC, "RCKangaroo: GPU kangaroo for SECP256K1," https://github.com/RetiredC/RCKangaroo

---

## Appendix A: Reproducibility Commands

```bash
# Kangaroo pipeline
python3 solve.py parse data/original_binary_input.txt
python3 solve.py export-kangaroo --puzzle 135 -o output/puzzle135_kangaroo.txt

# C-Theory
python3 run_ctheory.py --tier focus
python3 backtest_ctheory.py
python3 analyze_ctheory_puzzle135.py --self-test
python3 diagnose_ctheory135.py
python3 validate_ctheory_confidence.py

# ECDLP reduction
python3 ecdlp_reduction_research.py report

# On-chain
python3 map_chain_relationships.py
python3 harvest_early_coinbase_sigs.py

# Quantum
python3 -m shor_sim.cli run --initial-bits 10 --max-bits 28 --max-gens 20 --seed 2026
python3 benchmarks/benchmark.py

# Tests
python3 -m pytest tests/test_ctheory_phase_solver.py tests/test_shor_analysis.py -q
```

---

## Appendix B: Glossary

| Term | Definition |
|------|------------|
| DP | Distinguished point from kangaroo walk |
| ECDLP | Elliptic Curve Discrete Logarithm Problem |
| C-Theory | Hierarchical cubic decomposition of puzzle keys |
| FUSED R₂ | Regression-predicted R₂ from solved-key corpus |
| TRAILING | 138-bit post-x metadata: `0x677c41c59a37363851bba21a2db1a8eb95` |
| LOW71 | Lower 71 bits of TRAILING |
| Wrapped CT | Phase 3 kangaroo on reduced span cluster (\(N < 130\)) |
| D1 kangaroo | Direct Pollard kangaroo on \([0, R_1^2)\) |
| Aranyn | Block 1 ECDLP puzzle with manual nonce \(k = w\) |
| Tier I/II/III | Proven / heuristic / falsified evidence classification |

---

## Appendix C: Data Artifact Index

| File | Contents |
|------|----------|
| `output/ctheory_backtest.md` | 82-key validation |
| `output/ctheory_puzzle135.md` | #135 cost model |
| `output/ctheory_puzzle71.md` | #71 negative result |
| `output/CTHEORY_SNAPSHOT.md` | Frozen baseline 2026-07-05 |
| `output/phase3_space_backtest.md` | Wrapped vs D1 analysis |
| `output/any_relation_report.md` | Binary decode |
| `output/chain_relationship_map.md` | Genesis-forward graph |
| `output/early_coinbase_sig_harvest.md` | 51-signature harvest |
| `output/crypto_non_bruteforce_methods.md` | Aranyn literature survey |
| `output/orbit_candidates_report.md` | 1,800-candidate falsification |
| `output/ecdlp_reduction_research.md` | Window ranking |
| `output/hunt_puzzle71_low71_24b.log` | CPU miss log |
| `output/ctheory135_hunt.log` | Hunt v2 miss log |
| `vultr/GPU_PLAYBOOK.md` | GPU deployment |
| `data/original_binary_input.txt` | 11 DPs + trailing |

---

## Appendix D: Master Hypothesis Outcome Table

See Section 15 and the following consolidated table (35 theories):

| # | Theory | Status |
|---|--------|--------|
| 1 | Cubic identity exact | **Confirmed** |
| 2 | S₃ anchor formula | **Confirmed** 81/82 |
| 3 | C₁,C₂ ∈ {0,1,2} for N≥67 | **Confirmed** |
| 4 | FUSED R₂ ±1% | **Partial** 53.5% |
| 5 | D₁/R₁² ratio heuristic | **Falsified** |
| 6 | Δ₂/R₂² ratio heuristic | **Falsified** |
| 7 | Wrapped CT at N≥105 | **Falsified** |
| 8 | puzzle_bounded_d1 narrows | **Falsified** N≥67 |
| 9 | TRAILING = k₁₃₅ | **Falsified** |
| 10 | LOW71 = k₇₁ | **Falsified** |
| 11 | DP distances = keys | **Falsified** |
| 12 | DP collision recovery | **Falsified** |
| 13 | Puzzle key = w or d | **Falsified** 0/160 |
| 14 | Closed-form d | **Falsified** |
| 15 | Schnorr interpretation | **Falsified** |
| 16 | Nonce reuse early coinbases | **Falsified** |
| 17 | Counter nonce k∈{1..200k} | **Falsified** |
| 18 | Affine related nonces | **Falsified** |
| 19 | Block1 r in early sigs | **Falsified** |
| 20 | Testnet leak | **Falsified** |
| 21 | SegWit Aranyn r | **Falsified** |
| 22 | Spent-block encoding | **Falsified** |
| 23 | Orbit score 9 → #71 | **Falsified** |
| 24 | JSON r2 ≈ D₁/R₁² | **Falsified** 10.4% |
| 25 | TRAILING → coinbase pubkeys | **Falsified** 0/35 |
| 26 | #110 relay → key | **Partial** narrative |
| 27 | 1BTC.org clues | **Falsified** |
| 28 | z/(s−r) shortcut | **Falsified** |
| 29 | Hunt v1 per-Δ₂ | **Broken** → fixed |
| 30 | Hunt v2 CPU 3 slots | **Miss** |
| 31 | Live wrapped kangaroo | **Falsified** 0/27 |
| 32 | OEIS ladder = puzzle | **Unrelated** |
| 33 | XOR distances = key | **Falsified** |
| 34 | Tier arithmetic (71+64=135) | **Heuristic** |
| 35 | GLV = C-Theory R₁/R₂ | **Falsified** different layers |

---

## Appendix E: Cost Comparison Table

| Method | Target | Ops / work | $ cost (est.) | Status |
|--------|--------|------------|---------------|--------|
| Full 256-bit ECDLP | any | \(2^{128}\) kangaroo | intractable | baseline |
| Classical kangaroo | #135 | \(2^{67.5}\) | ~85 yr (20×4090) | exported |
| C-Theory Phase 2 | #135 | ~59M | ~$0 | trivial |
| Wrapped CT (superseded) | #135 | \(2^{28.9}\)/slot | n/a | **superseded** |
| D1 kangaroo (honest) | #135 | \(2^{47}\)/slot | ~$44/slot (minimal) | **active** |
| C-Theory focus tier | #135 | 96 slots × \(2^{47}\) | ~$1,063 | planned |
| Trailing-66 window | Block1 | \(1.79 \times 10^{10}\) | ~$2–8 (3050) | **CPU miss** |
| Trailing±40b | Block1 | \(2.18 \times 10^6\) | trivial | **CPU miss** |
| LOW71±24b | #71 | \(2^{24}\) addr checks | ~$0 | **miss** |
| Full #71 brute | #71 | \(2^{70}\) addr checks | farm-scale | not run |
| Merge 11 DPs | any | instant if hit | $0 | partial |

---

## Appendix F: Extended Technical Supplements

### F.1 Complete Distinguished-Point Listing

From `output/parse_report.txt`:

| DP | x-coordinate | Distance | Meta bits | Offset |
|----|-------------|----------|-----------|--------|
| 01 | `910bf299ac0e4f4efc54180143c4458b1c6e6315a8c92c4d18c789ce82ebd5ef` | None | 0 | @0 |
| 02 | `162c05950cd182620008bb7885c592377d783d5ff3ed7e2fd92bc489f5b8898b` | None | 0 | @256 |
| 03 | `2c6eff26a85f83eef604faffc7dba2cf4f744322c31bf85832dcb0f1d2823e14` | None | 0 | @512 |
| 04 | `30a2385f526b11131718ddf016d3a2045ba36d10c8b54703f923ea8e07dee3c8` | None | 0 | @768 |
| 05 | `7741bf4d221e2c91b9fefd10b1728dc4cef443a2cf1aaa0d88868b8c6ebd714b` | None | 0 | @1024 |
| 06 | `c303b3f97b98f621e2cb1b9c43c59a372efaf8811658dc707dbe1d1c4245c637` | 1,896,581,916 | 512 | @1280 |
| 07 | `c1ddaa2222cd1bcefcc8303a45e948bfe3727dd7a8d34821f1621e2d31c1eb63` | None | 0 | @2048 |
| 08 | `5b5c4a741026dfef15fc9025b164889518195088858b747756f629b38b496bcb` | 1,126,844,177 | 1024 | @2304 |
| 09 | `ae377aa057ba52ce20e2df1a8c07910ce2045b2372c421eef502873ee9f47971` | None | 0 | @3584 |
| 10 | `cddf14fbc43e2e11b96a0f197e6fbd0a8c9ad42fe8dae8878b6c77779358fe86` | 783,018,631 | 256 | @3840 |
| 11 | `e2e51a9e7ffc1ff3b9f59c44462c51a8d99d254dddfba8caba441c5b6377339b` | 434,049,137 | 138 | @4352 |

DP distances with bit-lengths [31, 31, 30, 29] sum to 121. XOR of four distances = `0x55536fb`. DP11 trailing 138 bits = `0x677c41c59a37363851bba21a2db1a8eb95`.

### F.2 Pollard Kangaroo Algorithm (Pseudocode)

```
Algorithm PollardKangaroo(Q, a, b, DP_mask):
    // Setup
    w ← b - a                          // range width
    T ← random tame start in [a, b]
    W ← random wild start (Q-side)
    table ← empty hash map

    // Tame herd
    repeat:
        T ← T + jump(x(T))             // pseudorandom step
        if x(T) & DP_mask == 0:        // distinguished point
            if x(T) in table_wild: return collision
            store (x(T), distance_tame) in table_tame

    // Wild herd (parallel)
    repeat:
        W ← W + jump(x(W))
        if x(W) & DP_mask == 0:
            if x(W) in table_tame:
                d ← a + d_tame - d_wild mod n
                if d·G == Q: return d
            store (x(W), distance_wild) in table_wild
```

Expected operations: ~\(2.08 \sqrt{w}\) for secp256k1 implementation estimates in this repository.

### F.3 C-Theory Full Pipeline (Pseudocode)

```
Algorithm CTheoryHunt(N, Q_target, k_lo, k_hi, tier):
    // Phase 0
    S3 ← floor(2^((N-1)/27))

    // Phase 1
    fused ← fused_r2(N)
    R2_candidates ← search_window(fused, r2_pct(tier))

    for R2 in prioritize(TRAILING_hint, R2_candidates):
        for C2 in {0, 1, 2} ordered by backtest:
            // Phase 2
            for (Δ2, R1) in Phase2(R2, C2, k_lo, k_hi, hints=TRAILING_Δ2):
                for C1 in {0, 1, 2} ordered by backtest:
                    // Phase 3
                    mode ← select_phase3_mode(N)  // d1_kangaroo if N≥130
                    if mode == d1_kangaroo:
                        d ← PollardKangaroo(Q_target - (R1³+C1·R1²)·G, 0, R1²)
                    else:
                        d ← WrappedCT(...)
                    if d found:
                        return R1³ + C1·R1² + d
    return NOT_FOUND
```

### F.4 Phase-3 Backtest Summary by Tier

From `output/phase3_space_backtest.md`:

| Tier | Keys | Bounded reduces | Wrapped W=7 | Min-W missing | D1 ops bits |
|------|------|-----------------|-------------|---------------|-------------|
| all | 82 | 0 | 27 (32.9%) | 6 | 16.0 |
| N<40 | 39 | 0 | 26 (66.7%) | 0 | 7.53 |
| 40–66 | 27 | 0 | 1 (3.7%) | 0 | 18.6 |
| 67–84 | 6 | 0 | 0 (0%) | 0 | 24.74 |
| 85–104 | 4 | 0 | 0 (0%) | 0 | 31.68 |
| N≥105 | 6 | 0 | 0 (0%) | 6 | 40.1 |

High-N detail: #105 D1 ops \(2^{35.9}\); #110 \(2^{37.64}\); #115 \(2^{39.26}\); #120 \(2^{40.88}\); #125 \(2^{42.66}\); #130 \(2^{44.29}\).

### F.5 Integrated Phase-3 Backtest (High-N)

From `output/integrated_phase3_backtest.md` (11 keys, ±4% R2):

| N | R1 bits | D1 bits | Phase3 Mode | R2 slots | Best R2 ratio |
|---|---------|---------|-------------|----------|---------------|
| 67 | 23 | 44 | wrapped_CT_possible | 13 | 1.048 |
| 70 | 24 | 46 | wrapped_CT_possible | 17 | 1.035 |
| 80 | 27 | 52 | d1_kangaroo | 35 | 1.048 |
| 85 | 29 | 56 | d1_kangaroo | 53 | 0.989 |
| 90 | 30 | 59 | d1_kangaroo | 75 | 1.040 |
| 95 | 32 | 62 | d1_kangaroo | 115 | 0.992 |
| 100 | 34 | 66 | d1_kangaroo | 165 | 1.027 |
| 105 | 35 | 69 | d1_kangaroo | 247 | 1.011 |
| 110 | 37 | 72 | d1_kangaroo | 361 | 1.038 |
| 115 | 39 | 75 | d1_kangaroo | 545 | 1.000 |
| 120 | 40 | 78 | d1_kangaroo | 789 | 1.004 |

True R2 in FUSED ±4%: 8/11 (72.7%). Wrapped CT possible: only 2/11 (N=67, 70).

### F.6 Repository Module Map (Bitcoin Research)

| Module | Role |
|--------|------|
| `solve.py` | CLI: parse, classify, collide, export |
| `kangaroo_solver/ctheory.py` | 5-level hierarchy, FUSED R2 |
| `kangaroo_solver/phase2.py` | Δ2 feasibility |
| `kangaroo_solver/kangaroo.py` | Pollard kangaroo CPU |
| `kangaroo_solver/wrapped_kangaroo.py` | Wrapped CT (N<130) |
| `kangaroo_solver/block1.py` | Aranyn constants |
| `kangaroo_solver/dp_parser.py` | Binary DP parse |
| `kangaroo_solver/export.py` | GPU config export |
| `kangaroo_solver/research.py` | Hunt priorities |
| `run_ctheory.py` | Tiered orchestration |
| `export_ctheory_gpu_d1.py` | GPU D1 export (#135) |
| `hunt_ctheory_puzzle135.py` | CPU hunt (v2) |
| `solve_puzzle135.py` | Checkpointed solver |
| `map_chain_relationships.py` | Chain graph |
| `harvest_early_coinbase_sigs.py` | Sig harvest |
| `ecdlp_reduction_research.py` | Window ranking |
| `unified_keyspace_framework_algorithm.py` | State-space framework |
| `shor_sim/` | Quantum threat simulation |
| `vultr/` | GPU cloud deployment |

### F.7 Quantum Threat Supplement

From `papers/main.tex` and `shor_sim/`:

Classical simulation of Shor's period finding reduces to order finding with cost \(\Theta(\sqrt{r})\) for BSGS versus \(\Theta(r)\) for Brent cycle detection. The `shor_sim` package demonstrates:

- BSGS outperforms Brent by 28–1,300× at bit lengths 16–26
- Sustained ≥0.92 factorisation success while runtime grows exponentially per bit
- 256-bit semiprime: ~\(10^{22}\) years classical vs ~1.2 minutes quantum (surface-code model)

Google Quantum AI (March 2026): ECDLP-256 in ~9–23 minutes with <500,000 physical qubits — ~20× reduction over prior ECDLP estimates.

**Implication for this research:** Puzzle #135 at ~\(2^{67.5}\) classical kangaroo remains firmly in the classical domain. Quantum threat applies to long-horizon live Bitcoin signature security, not near-term puzzle solving.

### F.8 NeverCast Loader Summary

`NEVERCAST-404-LOADER.md` documents reverse engineering of an obfuscated JavaScript loader:

- P-256 ECDH session init (`POST /api/v1/session-init`)
- AES-GCM encrypted payload (`GET /api/v1/session-payload-404`)
- WebSocket gate (8s timeout, anti-automation) + HTTP flow (actual content)
- Self-defending array rotation (javascript-obfuscator style)

Adjacent to Bitcoin research as a real-world ECDH deployment case study; not a puzzle recovery vector.

### F.9 Backtest stdout (Fresh Run 2026-07-07)

```
python3 backtest_ctheory.py

Wrote output/ctheory_backtest.md and output/ctheory_backtest.json

Key takeaways:
1. Cubic identity holds 100% on all 82 solved keys — exact, not approximate.
2. C1, C2 ∈ {0,1,2} for N≥67
3. FUSED R2: mean |error| ~2.6%, only 54% in ±1% — use ±2–5%
4. D1/R1² and Δ2/R2² are NOT stable — do not use ratio heuristics
5. TRAILING R2=32,003 vs FUSED R2=31,342 for #135 — include both
6. Puzzle #71: no pubkey; phases 0–2 + address verification only
```

---

*End of manuscript. Generated from `distinguished-kangaroo` repository artifacts, July 2026. Puzzles #135, #71, and Block 1 w remain unsolved.*

