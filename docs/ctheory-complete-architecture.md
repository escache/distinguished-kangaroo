# C-Theory — Complete Step-by-Step Architecture

**Status:** August 2026 · Puzzle #135 **unsolved** on `main`  
**Canonical companions:** [`ctheory-diagram.md`](ctheory-diagram.md) (tower math) · [`../papers/cubic_primitive_layers.md`](../papers/cubic_primitive_layers.md) (L0–L8 layers)

This document is the **single end-to-end map** of C-Theory in this repository: mathematical core → search planner → hunt slots → execution → audit → falsified paths → adjacent systems.

---

## Master overview (all steps at a glance)

```mermaid
flowchart TB
    subgraph S1["① Targets"]
        T135["#135 pubkey-known"]
        T71["#71 HASH160"]
        TB1["Block 1 w"]
        T140["#140–#160"]
    end

    subgraph S2["② Math core (Tier I)"]
        TOWER["Cubic tower<br/>k = R₁³ + C₁·R₁² + D₁"]
        ANCHOR["Anchor tower<br/>S_L = ⌊2^((N−1)/3^L)⌋"]
        DECOMP["decompose_full(k)"]
    end

    subgraph S3["③ Calibration"]
        BT["82-key backtest"]
        LOO["Leave-one-out tests"]
        THM["ctheory_arithmetic theorems"]
    end

    subgraph S4["④ Search planner (Tier II)"]
        FUSED["FUSED R₂"]
        R2N["R₂ narrowing ladder"]
        D1N["D₁ ratio bands"]
        D2H["Strategic Δ₂ hints"]
    end

    subgraph S5["⑤ Slot factory"]
        EXPAND["expand(Σ, max_slots)"]
        HS["HuntSlot[]"]
        PLAN["HuntPlan + priority"]
    end

    subgraph S6["⑥ Contract & gate"]
        SC["slot_contract v1.1"]
        TD["tier_discipline"]
        DENY["Tier III deny list"]
    end

    subgraph S7["⑦ Execution"]
        RUST["Rust kangaroo_fast"]
        CUDA["CUDA d1_search"]
        GPU["GPU fleet / Vultr"]
    end

    subgraph S8["⑧ Audit"]
        BEC["Bounded ECDLP Certificate"]
        HIT["HIT: k·G = P"]
        MISS["MISS: branch falsified"]
    end

    subgraph S9["⑨ Adjacent (advise only)"]
        RB["Relation Bundle L3"]
        SIDE["OSINT · weak entropy · Shor"]
        SIM["ctheory_sim loop"]
        AF["agentflow runbook"]
    end

    T135 --> DECOMP
    DECOMP --> TOWER
    T135 --> ANCHOR
    TOWER --> BT
    ANCHOR --> BT
    BT --> LOO
    LOO --> FUSED
    FUSED --> R2N
    R2N --> D2H
    D2H --> D1N
    D1N --> EXPAND
    EXPAND --> HS
    HS --> PLAN
    PLAN --> SC
    SC --> TD
    TD --> DENY
    DENY --> RUST
    RUST --> CUDA
    CUDA --> GPU
    GPU --> HIT
    GPU --> MISS
    HIT --> BEC
    MISS --> BEC
    RB -.-> FUSED
    SIDE -.-> FUSED
    SIM -.-> EXPAND
    AF --> SC
```

---

## Step ① — Puzzle targets (entry points)

```mermaid
flowchart LR
    subgraph PUBKEY["Pubkey-known (kangaroo-eligible)"]
        P135["#135 · 13.5 BTC<br/>C-Theory focus"]
        P140["#140–#160<br/>classical kangaroo"]
    end

    subgraph HASH["HASH160-only"]
        P71["#71 · unsolved<br/>BitCrack / weak entropy"]
    end

    subgraph BLOCK1["Block 1 coinbase"]
        W["w scalar ~256-bit<br/>GLV-relevant"]
    end

    P135 --> CT["C-Theory hunt stack"]
    P140 --> CK["Classical kangaroo only"]
    P71 --> WE["weak_entropy_executor"]
    W --> GLV["Block1 GLV / reduction"]
```

| Target | Search space | Primary path | Status |
|--------|-------------|--------------|--------|
| #135 | 2^134 range | C-Theory D1 slots (~2^45–47/slot) | **UNSOLVED** |
| #71 | HASH160 | Weak-entropy / BitCrack side path | UNSOLVED |
| Block 1 w | ~256-bit | GLV 2D kangaroo | UNSOLVED |
| #140+ | 2^139+ | Plain Pollard kangaroo | UNSOLVED |

---

## Step ② — Cubic tower (mathematical core)

Every private key `k` is re-encoded as nested cubic triples:

```
X = R³ + C·R² + remainder
```

```mermaid
flowchart TB
    K["Private key k"]

    subgraph L1["Level 1"]
        R1["R₁ = ⌊k^(1/3)⌋"]
        C1["C₁ ∈ {0,1,2}"]
        D1["D₁ ∈ [0, R₁²)<br/><b>Phase 3 hunt target</b>"]
    end

    subgraph L2["Level 2"]
        R2["R₂ = ⌊R₁^(1/3)⌋"]
        C2["C₂ ∈ {0,1,2}"]
        D2["Δ₂ ∈ [0, R₂²)<br/><b>Phase 2 hunt target</b>"]
    end

    subgraph L3["Level 3"]
        S3["S₃ = ⌊R₂^(1/3)⌋"]
        G3["γ₃ ∈ {0..6}"]
        D3["δ₃ ∈ [0, S₃²)"]
    end

    subgraph L4["Level 4"]
        S4["S₄"]
        G4["γ₄"]
        D4["δ₄"]
    end

    subgraph L5["Level 5"]
        S5["S₅"]
        G5["γ₅"]
        D5["δ₅"]
    end

    K --> R1 & C1 & D1
    R1 --> R2 & C2 & D2
    R2 --> S3 & G3 & D3
    S3 --> S4 & G4 & D4
    S4 --> S5 & G5 & D5

    K -.->|"k = R₁³ + C₁·R₁² + D₁"| L1
    R1 -.->|"R₁ = R₂³ + C₂·R₂² + Δ₂"| L2
    R2 -.->|"R₂ = S₃³ + γ₃·S₃² + δ₃"| L3
```

**Module:** `kangaroo_solver/ctheory.py` → `decompose_full(k)`  
**Tier I claim:** exact round-trip on **82/82** solved keys (N=1..130).

---

## Step ③ — Anchor tower (deterministic from N)

Anchors need **no key material** — computed from puzzle number alone:

```
S_L = ⌊2^((N−1) / 3^L)⌋     for L = 3, 4, 5, 6, 7, 8
```

```mermaid
flowchart TB
    N["Puzzle number N"]

    N --> S8["S₈ = ⌊2^((N−1)/6561)⌋"]
    N --> S7["S₇ = ⌊2^((N−1)/2187)⌋"]
    N --> S6["S₆ = ⌊2^((N−1)/729)⌋"]
    N --> S5["S₅ = ⌊2^((N−1)/243)⌋"]
    N --> S4["S₄ = ⌊2^((N−1)/81)⌋"]
    N --> S3["S₃ = ⌊2^((N−1)/27)⌋"]

    S8 -->|"decompose"| CHAIN["S₇, γ₈, δ₈ → … → S₃, γ₄, δ₄"]
```

**#135 anchors (exact):** S₃=31, S₄=3, S₅=1, γ₅=2, γ₄=0, δ₄=4  
**Verified:** 82/82 solved keys for levels 4–8; 81/82 at level 3 (S₃ formula).

---

## Step ④ — Decomposed vs undecomposed coordinates

```mermaid
flowchart LR
    subgraph DEC["Fully decomposed (known from k)"]
        direction TB
        R1b["R₁, C₁"]
        R2b["R₂, C₂"]
        S3b["S₃, γ₃"]
        S4b["S₄, γ₄"]
        S5b["S₅, γ₅"]
    end

    subgraph UNDEC["Undecomposed remainders (hunt targets)"]
        direction TB
        D1u["D₁ — Phase 3 kangaroo"]
        D2u["Δ₂ — Phase 2 enumeration"]
        D3u["δ₃ — γ₃ band"]
        D4u["δ₄ — γ₄ band"]
        D5u["δ₅ — γ₅ band"]
    end

    R1b --> R2b --> S3b --> S4b --> S5b
    R1b -.-> D1u
    R2b -.-> D2u
    S3b -.-> D3u
    S4b -.-> D4u
    S5b -.-> D5u
```

Optional `decompose_remainder()` splits any remainder further — **bijective but does not shrink search entropy**.

---

## Step ⑤ — Structural laws (Tier I)

```mermaid
flowchart TB
    subgraph LAWS["Proven structural identities"]
        L1["Cubic identity<br/>k = R₁³ + C₁·R₁² + D₁"]
        L2["S₃ = ⌊2^((N−1)/27)⌋<br/>81/82 exact"]
        L3["Anchor tower S₄…S₈<br/>82/82 exact"]
        L4["CLI fingerprint unique<br/>82/82 distinct"]
    end

  subgraph ARITH["Arithmetic theorems"]
        T1["slot_budget(N)"]
        T2["anchor criterion"]
        T3["digit bounds per level"]
        T4["kangaroo_ops ≈ 2.08·√W"]
    end

    LAWS --> ARITH
```

**Modules:** `ctheory.py`, `ctheory_arithmetic.py`, `set_bits.py`  
**Reproduce:** `python3 backtest_ctheory.py`, `python3 scripts/verify_ctheory_theorems.py`

---

## Step ⑥ — Corpus calibration (backtest loop)

```mermaid
flowchart LR
    CORPUS["82 solved keys<br/>N = 1..130"]
    DECOMP["decompose_full()"]
    STATS["Population stats<br/>ratios, ranks, bands"]
    LOO["Leave-one-out<br/>predict / verify"]
    SIGMA["Calibrate Σ(N)"]

    CORPUS --> DECOMP --> STATS --> LOO --> SIGMA
```

| Calibration output | Script | Used by |
|-------------------|--------|---------|
| FUSED R₂ formula | `backtest_ctheory.py` | `fused_r2(n)` |
| R₂ narrowing ladder | `analyze_search_narrowing.py` | `NARROW_PRESETS` |
| D₁ ratio bands | `analyze_d1_narrowing.py` | `HIGH_N_D1_RATIO_MIN/MAX` |
| Slot population | `backtest_all_keys_slots.py` | hunt sim |
| Integrated phase 3 | `backtest_integrated_phase3.py` | pipeline gates |

---

## Step ⑦ — Tier Surface Σ(N) (L1 search planner)

```mermaid
flowchart TB
    N["Puzzle N"]

    N --> SIGMA["TierSurface.for_puzzle(N)"]

    subgraph SIGMA_FIELDS["Σ(N) fields"]
        F1["fused_r2: float"]
        F2["d1_ratio_lo = 0.3167"]
        F3["d1_ratio_hi = 0.7744"]
        F4["r2_preset: two_phase | fused_1pct | …"]
        F5["d1_preset: full | high_n_minmax | two_phase_high_n"]
    end

    SIGMA --> SIGMA_FIELDS

    SIGMA_FIELDS --> OPS["Primitive operations"]
    OPS --> O1["narrow_r2(N, preset)"]
    OPS --> O2["narrow_d1(r1, c1, preset)"]
    OPS --> O3["loo_report(preset)"]
```

**Module:** `kangaroo_solver/ctheory_stack/tier_surface.py`  
**Tier:** II (LOO-validated heuristics, not proof system)

---

## Step ⑧ — Search narrowing ladder (R₂ phase)

```mermaid
flowchart TB
    FULL["Full feasible R₂ lattice<br/>#135: 2,429 values"]

    FULL --> P1["fused_1pct<br/>±1% around FUSED"]
    FULL --> P2["two_phase<br/>2429 → 1195 (−51%)"]
    FULL --> P3["fused_3pct<br/>±3% window"]
    FULL --> P4["drop_g3_3<br/>γ₃ filter"]
    FULL --> P5["gamma3_seq / gamma3_1"]

    P2 --> LOO["LOO: 6/12 at N≥75<br/>covers FUSED + TRAILING bands"]

    LOO --> RANK["Rank by |R₂ − FUSED|"]
    RANK --> ORDERED["Ordered R₂ job list"]
```

**#135 FUSED prediction:** R₂ ≈ **31,341** (LOO error ~2.7% for actual key — outside ±1%)

---

## Step ⑨ — Phase 0→3 hunt pipeline (detailed)

```mermaid
flowchart TB
    subgraph P0["Phase 0 — Anchors (free)"]
        A0["Compute S₃…S₈ from N"]
        A1["Derive γ₄, γ₅, δ₄ bands"]
    end

    subgraph P1["Phase 1 — R₂ hypothesis"]
        B0["Load feasible R₂ lattice"]
        B1["Apply narrowing preset"]
        B2["Rank by FUSED distance"]
        B3["Optional: TRAILING center (Tier II)"]
    end

    subgraph P2["Phase 2 — (R₂, C₂, Δ₂, C₁)"]
        C0["For each ranked R₂"]
        C1["C₂ ∈ {0,1,2}"]
        C2["strategic_delta2_hints()"]
        C3["enumerate_feasible_delta2()"]
        C4["C₁ search order (tight: C₁=2)"]
        C5["R₁ = R₂³ + C₂·R₂² + Δ₂"]
        C6["Check R₁ ∈ puzzle range"]
    end

    subgraph P3["Phase 3 — D₁ kangaroo"]
        D0["puzzle_bounded_d1(R₁, C₁, range)"]
        D1["Apply D₁ preset narrowing"]
        D2["Q = P − (R₁³ + C₁·R₁²)·G"]
        D3["Pollard kangaroo on D₁"]
        D4["Recover k = R₁³ + C₁·R₁² + D₁"]
    end

    P0 --> P1 --> P2 --> P3
```

---

## Step ⑩ — Slot expansion (R₂ → HuntSlot)

```mermaid
flowchart TB
    R2JOB["Ranked (R₂, label)"]

    R2JOB --> LOOP["Nested enumeration"]

    subgraph LOOP_BODY["Per candidate"]
        C2["C₂ loop"]
        D2["Δ₂ hints (cap: DEFAULT_DELTA2_HINTS_MAX)"]
        C1["C₁ loop"]
        R1["R₁ = R₂³ + C₂·R₂² + Δ₂"]
        D1B["d1_lo, d1_hi = puzzle_bounded_d1()"]
        PRIO["priority = rank×10000 + c2×1000 + hint×10 + c1"]
    end

    LOOP --> LOOP_BODY
    LOOP_BODY --> DEDUP["Deduplicate (r2,c2,Δ₂,c1)"]
    DEDUP --> SORT["Sort by priority"]
    SORT --> CAP["Cap by export tier"]
    CAP --> SLOT["Assign id 0..N−1"]
```

### Export tier → slot count (#135)

| Tier | Builder | Typical slots | Role |
|------|---------|---------------|------|
| `minimal` | `build_minimal_slots()` | 1 | Single best bet |
| `narrow` | `build_narrow_slots()` | 96 | LOO two_phase + C₁=2 |
| `focus` | `build_focus_slots()` | ~99 | FUSED + strategic Δ₂ |
| `lattice` | `build_fused_ranked_slots()` | capped | Full lattice ranking |
| `anchor` | `build_anchor_slots()` | variable | Anchor-derived |
| `quick/normal/wide` | `build_wrapped_slots()` | % of lattice | Legacy % tiers |

**Module:** `kangaroo_solver/wrapped_export.py`

---

## Step ⑪ — HuntSlot structure (L2 atomic unit)

```mermaid
flowchart LR
    subgraph IDENTITY["Cubic branch (fixed)"]
        R2["R₂"]
        C2["C₂"]
        D2["Δ₂"]
        R1["R₁"]
        C1["C₁"]
    end

    subgraph SEARCH["Search geometry (bounded)"]
        DLO["d1_lo"]
        DHI["d1_hi"]
        PRE["d1_preset"]
        PH["d1_phase"]
    end

    subgraph META["Scheduling metadata"]
        ID["id"]
        PR["priority"]
        ALG["algorithm: d1_kangaroo"]
        LB["r2_label"]
    end

    subgraph DERIVED["Computed properties"]
        W["width = d1_hi − d1_lo + 1"]
        WB["width_bits"]
        OB["ops_bits ≈ log₂(2.08·√width)"]
        Q["Q = phase3_q_from_r1()"]
    end

    IDENTITY --> SEARCH --> META --> DERIVED
```

### Required contract fields

`id`, `r2`, `c2`, `delta2`, `r1`, `c1`, `d1_lo`, `d1_hi`, `d1_preset`

**Module:** `kangaroo_solver/ctheory_stack/hunt_slot.py`, `slot_contract.py`

---

## Step ⑫ — Hunt Stack composition

```mermaid
flowchart TB
    PUZZLE["get_puzzle(N)"]

    PUZZLE --> S1["TierSurface.for_puzzle()"]
    S1 --> S2["_raw_slots(tier, max_slots)"]
    S2 --> S3["Filter phase3_mode == d1"]
    S3 --> S4["HuntSlot.from_export_config() × N"]
    S4 --> S5["HuntPlan(puzzle, slots, tier, d1_preset)"]
    S5 --> S6["BoundedECDLPCert.from_plan()"]
    S6 --> S7["apply_shortcuts() — GPU advise"]
    S7 --> S8["plan_gpu_jobs()"]
    S8 --> S9["attach_contract_metadata()"]
    S9 --> S10["validate_manifest() — tier_discipline"]
    S10 --> OUT["HuntStack + manifest.json + config_*.txt"]
```

**Entry points:**
- `compose_hunt_stack()` — library API
- `scripts/compose_gpu_hunt_stack.py` — CLI
- `export_ctheory_gpu_d1.py` — GPU export

---

## Step ⑬ — Slot contract gate (frozen product surface)

```mermaid
flowchart TB
    MANIFEST["manifest.json"]

    MANIFEST --> CHECK1["assert_slot_fields()<br/>9 required fields"]
    CHECK1 --> CHECK2["validate_manifest()<br/>tier_discipline"]
    CHECK2 --> CHECK3["finalize_manifest()<br/>BEC digest"]

    subgraph ALLOWED["Allowed on hot path"]
        A1["layers: sigma + hunt_slot + bec"]
        A2["algorithms: d1_kangaroo, pwsk"]
        A3["d1_presets: full, high_n_minmax, two_phase_high_n"]
        A4["base: rust/kangaroo_fast"]
        A5["cuda: ctheory_modules/d1_search"]
    end

    subgraph BLOCKED["Tier III — rejected"]
        B1["wrapped_ct"]
        B2["trailing_as_key"]
        B3["blind_ratio"]
        B4["glv_d1"]
        B5["osint_narrow"]
        B6["shor_hotpath"]
        B7["weak_entropy_hotpath"]
        B8["bitcrack_135"]
    end

    CHECK3 --> ALLOWED
    CHECK2 -.->|"error if present"| BLOCKED
```

**Gate scripts:** `scripts/gate_unified_hunt.py`, `slot_contract.seal_manifest_for_gpu()`

---

## Step ⑭ — Runtime execution path

```mermaid
flowchart TB
    CONFIG["config_N.txt<br/>(d1_lo, d1_hi, Q hex)"]

    CONFIG --> REG["runtime registry"]
    REG --> RUST["Rust base: kangaroo_fast<br/>(smoke / fallback)"]
    REG --> CUDA["CUDA module: d1_search.cuh"]
    REG --> PSC["PSC / psckangaroo bridge<br/>(optional)"]

    CUDA --> GPU["GPU batch<br/>vultr/run_gpu_d1_batch.sh"]
    PSC --> GPU

    GPU --> RESULT{"Collision?"}
    RESULT -->|yes| RECOVER["k = R₁³ + C₁·R₁² + D₁<br/>verify k·G = P"]
    RESULT -->|no| NEXT["Next slot / tier escalation"]
```

**Cost reference (#135):**
- Classical full-range kangaroo: ~2^68 ops
- One D1 slot (measured): ~2^45–46 ops
- Theoretical tower floor: ~2^47 ops/slot

---

## Step ⑮ — BEC attestation (L4 audit)

```mermaid
flowchart LR
    MANIFEST["manifest.json"]
    LOGS["GPU run logs"]

    MANIFEST --> ATTEST["attest_result()"]
    LOGS --> ATTEST

    ATTEST --> BEC["BoundedECDLPCert"]

    subgraph BEC_FIELDS["BEC envelope"]
        F1["pubkey, puzzle_N"]
        F2["slots_searched[]"]
        F3["ops_attested, wall_time"]
        F4["result: HIT | MISS"]
        F5["k_hex (if HIT)"]
        F6["manifest_sha256"]
    end

    BEC --> BEC_FIELDS
    BEC_FIELDS --> VERIFY["verify_interval()<br/>verify_hit(): k·G = P"]
```

**Module:** `kangaroo_solver/bec.py`, `ctheory_stack/bec_cert.py`

---

## Step ⑯ — Primitive layers L0–L8 (full taxonomy)

```mermaid
flowchart TB
    subgraph IMPLEMENTED["Implemented"]
        L0["L0 CLI<br/>decompose_full / fingerprint"]
        L1["L1 Σ(N)<br/>TierSurface"]
        L2["L2 HuntSlot<br/>atomic bounded ECDLP"]
        L3["L3 RelationBundle<br/>DP + TRAILING split"]
        L4["L4 BEC<br/>audit envelope"]
        L8["L8 Set-bit audit<br/>CLI_fp, popcount tests"]
    end

    subgraph RESEARCH["Research / partial"]
        L5["L5 Lattice Commitment<br/>Merkle over R₂ lattice"]
    end

    subgraph FALSIFIED["Falsified / do not deploy"]
        L6["L6 GLV–Cubic Split<br/>degenerate at N≥105 D₁"]
        L7["L7 Cubic Share Encoding<br/>speculative anti-pattern"]
    end

    L0 --> L1 --> L2 --> L4
    L3 -.-> L1
    L8 -.-> L0
    L5 -.-> L2
    L6 -.->|"blocked"| L2
    L7 -.->|"blocked"| L2
```

---

## Step ⑰ — Relation Bundle (L3 advise path)

```mermaid
flowchart LR
    BIN["original_binary_input.txt<br/>(distinguished points)"]

    BIN --> PARSE["dp_parser.parse_file()"]
    PARSE --> TRAIL["TRAILING_138 split"]
    TRAIL --> WINDOWS["candidate_windows()"]
    TRAIL --> HYP["ctheory_hypothesis()"]
    HYP --> VERIFY["verify_key(TRAILING, P_135)<br/>= False (Tier III)"]

    PARSE --> RB["relation_bundle.json"]
    WINDOWS -.->|"advise π weights"| SIGMA["Σ(N)"]
```

**Module:** `kangaroo_solver/relation_bundle.py`  
**Role:** evidence packaging — **not** key recovery

---

## Step ⑱ — Side adapters (parallel, never hot path)

```mermaid
flowchart TB
    subgraph ADAPTERS["Side adapter targets"]
        A1["block1_reduction / block1_glv"]
        A2["puzzle71_hash160"]
        A3["weak_entropy families"]
        A4["shor_threat audit"]
        A5["osint_prior"]
        A6["bip32_prior"]
        A7["literature_agent"]
    end

    ADAPTERS -.->|"advise only<br/>never rewrite cubic identity"| SIGMA["Σ(N) / priors"]

    SIGMA -->|"hot path unchanged"| SLOTS["HuntSlot[]"]
```

**Enforced by:** `tier_discipline.TIER_III_FORBIDDEN`, `SIDE_ADAPTER_TARGETS`

---

## Step ⑲ — AgentFlow unified hunt runbook

```mermaid
flowchart TB
    A["A. Declare contract<br/>sigma+hunt_slot+bec"]
    A --> B["B. Priors advise only<br/>PWSK histogram, relation_bundle"]
    B --> C["C. Backtest surfaces<br/>R₂ + D₁ narrowing LOO"]
    C --> D["D. Compose GPU stack<br/>compose_gpu_hunt_stack.py"]
    D --> E["E. Seal + validate manifest"]
    E --> F["F. Optional PWSK budget allocate"]
    F --> G["G. GPU execute<br/>vultr batch / local"]
    G --> H["H. BEC attest result"]
```

**File:** `examples/ctheory_unified_hunt_runbook.json`  
**Run:** `python3 -m agentflow runbook examples/ctheory_unified_hunt_runbook.json --goal "p135 gpu unified"`

---

## Step ⑳ — ctheory_sim self-improvement loop

```mermaid
flowchart LR
    PARAMS["Parameters<br/>r2_pct, tier, max_slots, hints"]
    EMP["run_empirical_subprocess<br/>hunt pipeline sim"]
    ANALYSE["analyse()<br/>recovery rate, cost"]
    IMPROVE["improve_parameters()"]
    RAMP["ramp min_n per generation"]

    PARAMS --> EMP --> ANALYSE --> IMPROVE --> PARAMS
    IMPROVE --> RAMP
```

**Module:** `ctheory_sim/loop.py` → `self_improving_ctheory()`  
**Agents:** `.cursor/agents/ctheory-*-agent.md`

---

## Step ㉑ — Tier III graveyard (falsified primitives)

```mermaid
flowchart TB
    subgraph GRAVE["Do not promote to hot path"]
        WCT["Wrapped CT<br/>0/6 at N≥105, W=7"]
        TAK["TRAILING-as-key<br/>verify = False"]
        BR["Blind ratio KDF<br/>D₁/R₁² unstable 0.02–1.0"]
        POP["popcount(D₁) band<br/>LOO 5/16 — falsified"]
        ORB["Orbit score keys<br/>0/1800"]
        LOW["LOW71±24b scan<br/>16.8M miss"]
        CLI["CLI-from-N alone<br/>anchors collapse"]
    end

    GRAVE --> GATE["tier_discipline gate<br/>blocks at manifest seal"]
```

---

## Step ㉒ — Classical distinguished-point path (parallel workflow)

```mermaid
flowchart LR
    BIN["DP binary dump"]
    BIN --> PARSE["solve.py parse"]
    PARSE --> CLASS["Classify tame/wild"]
    CLASS --> COLL{"Collision?"}
    COLL -->|yes| RECOVER["d = k1 + tame − wild"]
    COLL -->|no| EXPORT["export-kangaroo config"]
    EXPORT --> GPU2["GPU classical kangaroo"]
```

**Used when:** no C-Theory structure assumed, or as sanity baseline.

---

## Step ㉓ — End-to-end sequence (#135 GPU hunt)

```mermaid
sequenceDiagram
    participant User
    participant Backtest
    participant Sigma as Σ(N)
    participant Export as wrapped_export
    participant Contract as slot_contract
    participant GPU
    participant BEC

    User->>Backtest: calibrate on 82 keys
    Backtest->>Sigma: FUSED, D₁ bands, R₂ presets
    User->>Export: --tier narrow --d1-preset two_phase_high_n
    Export->>Sigma: narrow_r2(two_phase)
    Sigma-->>Export: 1195 R₂ candidates
    Export->>Export: enumerate (C₂, Δ₂, C₁) → 96 slots
    Export->>Contract: seal_manifest_for_gpu()
    Contract-->>User: manifest.json + configs
    User->>GPU: vultr/run_gpu_d1_batch.sh
    loop each slot
        GPU->>GPU: kangaroo(d1_lo, d1_hi, Q)
    end
    GPU-->>BEC: HIT or MISS per slot
    BEC-->>User: attest(manifest, logs)
```

---

## Step ㉔ — Evidence tier decision tree

```mermaid
flowchart TB
    Q["New hypothesis H"]

    Q --> V1{"Exact on<br/>82/82 corpus?"}
    V1 -->|yes| T1["Tier I<br/>structural law"]
    V1 -->|no| V2{"LOO-validated<br/>search guidance?"}
    V2 -->|yes| T2["Tier II<br/>heuristic / prior"]
    V2 -->|no| V3{"Zero-hit scan<br/>or pubkey falsified?"}
    V3 -->|yes| T3["Tier III<br/>blocked from hot path"]
    V3 -->|no| T2B["Tier II pending<br/>needs more evidence"]

    T2 --> PROMOTE{"Verified on<br/>unsolved target?"}
    PROMOTE -->|yes| T1
    PROMOTE -->|no| T2
```

---

## Quick command map (reproduce each step)

| Step | Command |
|------|---------|
| ② Decompose | `python3 -c "from kangaroo_solver.ctheory import decompose_full; …"` |
| ⑤ Backtest | `python3 backtest_ctheory.py` |
| ⑧ R₂ narrowing | `python3 analyze_search_narrowing.py` |
| ⑧ D₁ narrowing | `python3 analyze_d1_narrowing.py` |
| ⑩ Export slots | `python3 export_ctheory_gpu_d1.py --puzzle 135 --tier narrow` |
| ⑫ Compose stack | `python3 scripts/compose_gpu_hunt_stack.py --tier narrow` |
| ⑬ Gate | `python3 scripts/gate_unified_hunt.py --manifest …` |
| ⑭ GPU batch | `bash vultr/run_gpu_d1_batch.sh` |
| ⑲ Runbook | `python3 -m agentflow runbook examples/ctheory_unified_hunt_runbook.json` |
| ⑳ Sim loop | `python3 -m ctheory_sim run --generations 3` |

---

## Honest scope boundary

C-Theory in this repo is **operational cryptography**:

- It makes ECDLP search **plannable, auditable, and composable**
- It does **not** break secp256k1 assumptions
- Tier II heuristics (FUSED, TRAILING) have **not** recovered #135
- The headline ~2^47/slot estimate is a **theoretical floor**; measured minimal slots are ~2^45–46

**All primary targets remain UNSOLVED at time of writing.**
