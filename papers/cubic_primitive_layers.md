# Cubic Primitive Layers — Research Memo

**Status:** Research proposal derived from C-Theory empirical results (July 2026)  
**Tier context:** Builds on Tier I structural laws; new artifacts are Tier I (exact) or Tier II (heuristic) unless noted.

---

## 1. What the results actually give us

The backtest corpus (82 solved keys, \(N=1..130\)) establishes three distinct *kinds* of output:

| Kind | Example | Cryptographic role |
|------|---------|-------------------|
| **Structural law** | \(k = R_1^3 + C_1 R_1^2 + D_1\) exact on 82/82 | Lossless re-encoding of \(k\) (not hiding) |
| **Deterministic anchor** | \(S_\ell = \lfloor 2^{(N-1)/3^\ell} \rfloor\) | Puzzle-tier index, not key derivation |
| **Calibrated surface** | FUSED \(R_2\), high-\(N\) \(D_1/R_1^2\) band | Search guidance with finite LOO risk |

These are **not** a new one-way function or commitment scheme by themselves. They are a **layered index + search planner** on top of secp256k1. New primitives must respect that boundary.

Empirical probes on the corpus:

- Coarse decomposition fingerprints are **unique across 82/82** keys (no collisions in tested hash).
- Tier codes \((N_5, \gamma_3, C_1, C_2, \lfloor 4 D_1/R_1^2 \rfloor)\) yield **79 distinct classes** for 82 keys (~1.04 keys/class).
- High-\(N\) \(D_1/R_1^2 \in [0.3167, 0.7744]\) — the only validated ≥50% D₁ narrowing surface.

---

## 2. Proposed new layers

### Layer L0 — Cubic Layer Index (CLI)

**Type:** Structural codec / artifact  
**Tier:** I (exact on known keys)

**Definition.** `CLI(k) → (N, S_3, \gamma_3, \gamma_4, \gamma_5, R_2, C_2, \Delta_2, R_1, C_1, D_1)` via `decompose_full(k)`.

**Primitive operations:**

- `encode(k) → CLI` — deterministic decomposition  
- `reconstruct(CLI) → k` — `reconstruct_full()`  
- `verify(CLI, P)` — check `reconstruct(CLI)·G = P`  
- `fingerprint(CLI) → bytes32` — hash of quantized tuple for dedup / audit

**Artifact:** `cli.json` per known or candidate key; ~35–45 bytes of semantic fields vs ~17 bytes for minimal \(k\) at #135 tier (CLI is **wider** but **more searchable**).

**Crypto use:** Not secrecy. Use for **key catalogs**, puzzle databases, and cross-wallet clustering (same CLI fingerprint family).

---

### Layer L1 — Tier Surface Σ(N)

**Type:** Prediction surface / narrowing primitive  
**Tier:** II (LOO-validated bands)

**Definition.** For puzzle tier \(N\), publish a surface:

\[
\Sigma(N) = \bigl(\text{FUSED}(N),\; R_2^{\pm p\%},\; \rho_{D}^{lo}(N),\; \rho_{D}^{hi}(N),\; \gamma_3^{\text{bands}}(N)\bigr)
\]

where \(\rho_D = D_1/R_1^2\). Current calibration (#105–130): \(\rho_D^{lo}=0.3167\), \(\rho_D^{hi}=0.7744\).

**Primitive operations:**

- `sigma(N) → Σ` — load calibrated surface from solved corpus  
- `narrow_r2(N, preset) → list[R2]` — `two_phase`, `fused_1pct`, etc.  
- `narrow_d1(r1, Σ) → (d1_lo, d1_hi)` — ratio band or two-phase complement  
- `loo_report(preset) → (hits, total)` — honesty metadata

**Artifact:** `sigma_135.json` versioned with corpus hash; ships with GPU manifests.

**Crypto use:** **Search planner**, not proof system. Analogous to S-box tables in block ciphers — fixed public parameters that shrink implementation work.

---

### Layer L2 — Hunt Slot (HS)

**Type:** Composable search primitive  
**Tier:** I (structure) + II (prior ordering)

**Definition.** A Hunt Slot is the minimal atomic unit of bounded ECDLP work:

```
HS = (puzzle_N, pubkey, R2, C2, Δ2, R1, C1, d1_lo, d1_hi, phase3_mode, priority, tier)
```

Already emitted by `wrapped_export.build_narrow_slots()` and `export_ctheory_gpu_d1.py`.

**Primitive operations:**

- `expand(Σ, max_slots) → list[HS]` — lattice × Δ₂ hints × C₁ order  
- `to_kangaroo_config(HS) → (lo, hi, Q, max_steps)` — RCKangaroo file  
- `expected_ops(HS) → float` — √-law estimate  
- `compose(HS₁, HS₂, …) → HuntPlan` — ordered slot list with cost sum

**Artifact:** `manifest.json` (exists today); should add `corpus_version`, `sigma_version`, `loo_tier`.

**Crypto use:** Standardizes **verifiable bounded search** — third parties can replay the same slot without trusting opaque GPU logs.

---

### Layer L3 — Relation Bundle (RB)

**Type:** Binary–chain artifact schema  
**Tier:** II (TRAILING structure confirmed; key link falsified)

**Definition.** Parse the distinguished-point binary into typed sub-artifacts:

```
RB = (
  prompt: "any relation?",
  dp_points: list[(x, distance_opt)],
  trailing: TRAILING_138,
  dist32: TRAILING_138 >> 106,
  rest106: TRAILING_138 & (2^106 - 1),
  low71: TRAILING_138 & (2^71 - 1),
  xor_dist: 0x55536FB,
)
```

**Primitive operations:**

- `parse(binary) → RB` — `dp_parser`  
- `centers(RB) → list[SearchWindow]` — `reduction.candidate_windows`  
- `ctheory_hypothesis(RB) → CLI_partial` — decompose TRAILING as *candidate* CLI  
- `verify_key(RB, P) → bool` — **False** for TRAILING vs #135 pubkey (Tier III result)

**Artifact:** `relation_bundle.json` — single schema linking DP file, TRAILING split, and derived C-Theory hypothesis.

**Crypto use:** **Evidence packaging** for OSINT / chain forensics, not key recovery. Enables composable pipelines: `RB → centers → HS`.

---

### Layer L4 — Bounded ECDLP Certificate (BEC)

**Type:** Audit / accountability artifact  
**Tier:** I (interval math) + II (slot choice)

**Definition.** After a hunt (hit or miss), publish a certificate:

```
BEC = {
  pubkey, puzzle_N,
  slots_searched: list[(r2,c2,delta2,r1,c1,d1_lo,d1_hi)],
  ops_attested, wall_time,
  result: HIT|MISS,
  k_hex (if HIT),
  manifest_sha256,
}
```

**Primitive operations:**

- `attest(manifest, logs) → BEC`  
- `verify_interval(BEC, slot_i)` — check \(D_1 \in [d1\_lo, d1\_hi]\) and \(k \in\) puzzle range  
- `verify_hit(BEC)` — `k·G = P` via secp256k1

**Crypto use:** Not zero-knowledge. This is **transparent audit** — proves the hunter searched declared bounds. Useful for bounty programs, pooled hunts, and reproducibility.

---

### Layer L5 — Lattice Commitment (LC) — *research only*

**Type:** Merkle commitment over discrete search space  
**Tier:** III until implemented

**Idea.** Let \(L_N\) = full feasible \(R_2\) lattice (#135: 2,429 values). Compute `root = Merkle(L_N)`. A narrow preset `S ⊂ L_N` yields `proof(r2) → path` showing \(r_2 \in L_N\).

**Primitive operations:**

- `merkle_root(N) → root`  
- `membership(r2, root) → proof`  
- `verify_subplan(S, root) → bool` — prove searched set is subset of committed lattice

**Crypto use:** **Transparency for distributed search** — pool operators prove they only searched committed candidates. Does not hide \(k\) or speed up ECDLP without breaking assumptions.

---

### Layer L6 — GLV–Cubic Split (GCS) — *implementation gap*

**Type:** Acceleration primitive for Phase 3  
**Tier:** III for \(D_1\) at high-\(N\) (GLV degenerate when \(D_1 \ll n\))

**Idea.** Compose cubic decomposition (outer) with GLV 2D kangaroo (inner):

```
k = R1³ + C1·R1² + D1
D1·G = Q  →  2D kangaroo on (k1, k2) where D1 ≡ k1 + λ·k2 (mod n)
```

**Result on corpus:** For \(N \geq 105\), GLV splits \(D_1\) into \((|D_1|, 0)\) — **no dimension reduction**. GCS is viable only when inner scalar approaches 128-bit balance (late puzzles #150+ or full-width scalars).

**Artifact:** `gcs_eligibility(N, d1_bits) → bool` gate in `phase3_mode`.

---

### Layer L7 — Cubic Share Encoding (CSE) — *speculative*

**Type:** Secret-sharing *shape* (not threshold EC)  
**Tier:** III — not validated

**Idea.** Treat \((R_1, C_1, D_1)\) as multiplicative/additive shares of \(k\) in ℤ. Without a dealer model tied to pubkey structure, this is **not** standard Shamir and provides no proven security.

**Recommendation:** Do not deploy. Document as **anti-pattern** unless a puzzle creator protocol is discovered.

---

## 3. Composition architecture (C-Theory Hunt Stack)

Mirror the AgentFlow NSV pattern (`agentflow/nsv.py`): **typed primitives with composable ports**.

```
┌─────────────┐    ┌──────────────┐    ┌─────────────┐    ┌──────────────┐
│ RelationBundle│──►│ TierSurface  │──►│ HuntSlot[]  │──►│ KangarooConfig│
│   (RB)      │    │    Σ(N)      │    │    (HS)     │    │   + BEC      │
└─────────────┘    └──────────────┘    └─────────────┘    └──────────────┘
       │                  ▲
       │            ┌─────┴─────┐
       └──────────►│ CLI/TRAILING│  (hypothesis branch, Tier II)
                   └───────────┘
```

**Port types (proposed):**

| Port | Type | Producer | Consumer |
|------|------|----------|----------|
| `puzzle` | `PuzzleTarget` | `puzzle_db` | `Σ`, `expand` |
| `rb` | `RelationBundle` | `parse` | `centers`, `ctheory_hypothesis` |
| `sigma` | `TierSurface` | `calibrate` | `narrow_r2`, `narrow_d1` |
| `slots` | `list[HuntSlot]` | `expand` | `export_gpu`, `hunt` |
| `bec` | `BoundedECDLPCert` | `attest` | audit / publication |

This unifies today’s silos: `ecdlp_reduction_research.py`, `export_ctheory_gpu_d1.py`, and `analyze_*_narrowing.py`.

---

## 4. Artifacts to produce (concrete deliverables)

| Artifact | Format | Source layer | Exists? |
|----------|--------|--------------|---------|
| `cli_<n>.json` | JSON | L0 CLI | partial (`decompose_full`) |
| `sigma_135.json` | JSON | L1 Σ | partial (`d1_narrowing` constants) |
| `manifest.json` | JSON | L2 HS | **yes** |
| `relation_bundle.json` | JSON | L3 RB | **no** (proposed) |
| `bec_<run_id>.json` | JSON | L4 BEC | **no** (proposed) |
| `lattice_root_135.txt` | hex | L5 LC | **no** |
| `hunt_stack.toml` | TOML | composition | **no** (NSV-style) |

---

## 5. What *not* to build (falsified → Tier III)

| Proposed primitive | Why it fails |
|------------------|--------------|
| Ratio-KDF (blind \(D_1/R_1^2\)) | Distribution 0.02–1.0; not stable |
| Wrapped-CT accelerator | 0/6 at N≥105 for W=7; large W impractical |
| TRAILING-as-key extractor | `verify_private_key(TRAILING, P_135) = False` |
| CLI-from-\(N\) alone | Anchors collapse; \(\gamma,\delta\) bands too wide |
| Cubic ZK proof of key | Reduces to ECDLP; no free proof |

---

## 6. Recommended implementation order

1. **L2 + L4** — Extend `manifest.json` → full BEC (low effort, immediate audit value)  
2. **L1** — Versioned `sigma_N.json` generator from backtest scripts  
3. **L3** — `relation_bundle.json` exporter from `data/original_binary_input.txt`  
4. **L0** — `cli encode/decode` CLI subcommand  
5. **Composition** — `hunt_stack.toml` + registry (port AgentFlow NSV pattern)  
6. **L5** — Merkle lattice (if distributed pool needs transparency)  
7. **L6** — Revisit GLV–Cubic only at \(N \geq 150\) or Block 1 full-width \(w\)

---

## 7. Research questions opened

1. **Does a puzzle creator protocol exist?** If keys were generated as `k = g(N, seed)` with anchors fixed, \(\Sigma(N)\) becomes a **generation surface**, not just search heuristics — test when #131+ solve.

2. **Can CLI fingerprint cluster on-chain keys?** Scan spent puzzle solves for CLI families linked to coinbase consolidation (OSINT layer).

3. **Is RB→HS composition better than FUSED alone?** LOO A/B: TRAILING-derived centers vs FUSED-only slot ordering.

4. **BEC as bounty standard?** External solvers submit BEC + hit; verifiers check bounds without trusting private GPU logs.

---

## 8. Relation to standard cryptography

| Standard primitive | C-Theory layer analogue |
|--------------------|-------------------------|
| Hash function | `fingerprint(CLI)` — indexing only |
| Commitment | LC (Merkle over lattice) — transparency, not hiding |
| KDF | **None validated** — \(\Sigma(N)\) is not a KDF |
| ZK proof | **Not available** without ECDLP break |
| MAC / signature | BEC attestation (audit trail, not unforgeability) |

**Bottom line:** The honest new layer is a **Cubic Hunt Stack** — structured artifacts (CLI, Σ, HS, RB, BEC) that make ECDLP search **plannable, auditable, and composable**. Security properties remain those of secp256k1; the innovation is **operational cryptography**: turning decomposition laws into machine-verifiable hunt plans.

---

*Reproduce calibration: `python3 analyze_d1_narrowing.py`, `python3 analyze_search_narrowing.py`, `python3 backtest_deeper_decomposition.py`, `python3 analyze_set_bits.py`*

---

## 9. Set-bit layer (L8) — audit results

**Module:** `kangaroo_solver/set_bits.py` · **Report:** `output/set_bits_audit.md`

### CLI fingerprint (Tier II — clustering, not narrowing)

```
CLI_fp = (γ₃, C₁, C₂, quantile(D₁/R₁²), popcount(D₁), D₁ & 0xFFFF)
```

- **82/82** solved keys → **82** unique fingerprints (no collisions)
- Attach to BEC manifests for audit / cross-run deduplication

### Popcount / creator protocol (Tier III — falsified)

| Test | Result |
|------|--------|
| `popcount(k)` vs N/2 | Mean error **2.1** bits; **1** outlier (N=48) |
| `pop(D₁)` ±15% LOO band | **5/16** — **falsified** for narrowing |
| `corr(D₁/R₁², pop(D₁))` | **0.32** — too weak |
| TRAILING popcount | **68/135** (50.4%) — random-like |

**Conclusion:** Hamming-weight bias does **not** support a creator-generation law on the solved corpus. Σ(N) remains a search planner until #131+ validates tighter bands.

### TRAILING Hamming (Tier II — baseline)

- `Hamming(TRAILING, k)` for solved N≥67: **60–75** (mean **66**)
- Use as **rejection filter** for candidate keys claiming metadata origin (expect ~66 bit difference, not 0)

### Set-bit ideas — status

| Idea | Tier | Status |
|------|------|--------|
| `popcount(k) ≈ N/2` narrowing | III | Falsified (by puzzle construction) |
| `pop(D₁)` band for #135 | III | LOO 5/16 — falsified |
| CLI_fp + mask_lo16 clustering | II | **Implemented** — unique per solved key |
| Block height → bit index | III | Falsified (`early_spent_encoding_trace.md`) |
| TRAILING Hamming vs k | II | Baseline documented |

