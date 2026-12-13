# C-Theory architecture diagram

Hierarchical Cubic Theory (C-Theory) re-encodes a Bitcoin puzzle private key `k` as a
nested cubic tower, then uses that structure to drive a phased GPU hunt. See
[`kangaroo_solver/ctheory.py`](../kangaroo_solver/ctheory.py) and the
[wiki glossary](../wiki/Glossary.md).

**Full step-by-step map (all layers, gates, side paths):**
[`ctheory-complete-architecture.md`](ctheory-complete-architecture.md)

**Related reports**

- Undecomposed remainder analysis: run `python3 analyze_undecomposed_levels.py`
- **Phase 2/3 only (D₁ & Δ₂ on all keys):** run `python3 analyze_phase23_remainders.py`
- Entropy limits of deeper recursion: run `python3 analyze_deeper_decomposition_limits.py`
- Figures: run `python3 scripts/plot_ctheory_figures.py` → `papers/figures/`

![C-Theory tower #135 — decomposed R/S chain vs remainder bit widths](../papers/figures/fig_ctheory_tower_p135.png)

![Undecomposed remainder fill ratios across solved keys](../papers/figures/fig_undecomposed_fill.png)

Generate with: `python3 scripts/plot_ctheory_figures.py`

---

## 1. The cubic tower

Every level uses the same template: `X = R³ + C·R² + remainder`.

```mermaid
flowchart TB
    subgraph key["Private key k (puzzle #N)"]
        K["k"]
    end

    subgraph L1["Level 1 — key layer"]
        R1["R₁  (cube root of k)"]
        C1["C₁ ∈ {0,1,2}"]
        D1["D₁ ∈ [0, R₁²)  ← Phase 3 kangaroo"]
        K --> R1
        K --> C1
        K --> D1
    end

    subgraph L2["Level 2 — R₁ layer"]
        R2["R₂  (cube root of R₁)"]
        C2["C₂ ∈ {0,1,2}"]
        D2["Δ₂ ∈ [0, R₂²)  ← Phase 2 search"]
        R1 --> R2
        R1 --> C2
        R1 --> D2
    end

    subgraph L3["Level 3 — R₂ layer"]
        S3["S₃  (cube root of R₂)"]
        G3["γ₃ ∈ {0..6}"]
        D3["δ₃ ∈ [0, S₃²)"]
        R2 --> S3
        R2 --> G3
        R2 --> D3
    end

    subgraph L4["Level 4"]
        S4["S₄"]
        G4["γ₄"]
        D4["δ₄"]
        S3 --> S4
        S3 --> G4
        S3 --> D4
    end

    subgraph L5["Level 5"]
        S5["S₅"]
        G5["γ₅"]
        D5["δ₅"]
        S4 --> S5
        S4 --> G5
        S4 --> D5
    end

    K -.->|"k = R₁³ + C₁·R₁² + D₁"| L1
    R1 -.->|"R₁ = R₂³ + C₂·R₂² + Δ₂"| L2
    R2 -.->|"R₂ = S₃³ + γ₃·S₃² + δ₃"| L3
```

**Tier I (proven):** `decompose_full(k)` round-trips on all 82 solved puzzle keys.

Levels 6–8 extend the anchor tower: `S₅ → S₆ → S₇ → S₈` with the same cubic form.

---

## 2. Decomposed vs undecomposed coordinates

The **R/S chain** is fully expanded by `decompose_full()`. The **remainder digits**
at each level stay opaque until search (or optional `decompose_remainder()` recursion).

```mermaid
flowchart LR
    subgraph decomposed["Fully decomposed (known from k)"]
        direction TB
        R1b["R₁"]
        R2b["R₂"]
        S3b["S₃"]
        S4b["S₄"]
        S5b["S₅"]
        C1b["C₁"]
        C2b["C₂"]
        G3b["γ₃"]
        G4b["γ₄"]
        G5b["γ₅"]
    end

    subgraph undecomposed["Undecomposed remainders (hunt targets)"]
        direction TB
        D1u["D₁  — Phase 3 kangaroo"]
        D2u["Δ₂  — Phase 2 scan"]
        D3u["δ₃  — γ₃ band"]
        D4u["δ₄  — γ₄ band"]
        D5u["δ₅  — γ₅ band"]
    end

    R1b --> R2b --> S3b --> S4b --> S5b
    R1b -.-> D1u
    R2b -.-> D2u
    S3b -.-> D3u
    S4b -.-> D4u
    S5b -.-> D5u
```

Each undecomposed remainder can be split further:

```
rem = R₀³ + C₀·R₀² + ε    (decompose_remainder)
```

This is always bijective but **never shrinks** the search interval — see
[undecomposed levels analysis](../output/undecomposed_levels.md) (generated).

---

## 3. Anchor tower (deterministic from N)

For puzzle number `N`, anchors need no key material:

```
S_L = ⌊2^((N−1) / 3^L)⌋     L = 3, 4, 5, 6, 7, 8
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

    S8 -->|"decompose"| S7d["S₇, γ₈, δ₈"]
    S7d --> S6d["S₆, γ₇, δ₇"]
    S6d --> S5d["S₅, γ₆, δ₆"]
    S5d --> S4d["S₄, γ₅, δ₅"]
    S4d --> S3d["S₃, γ₄, δ₄"]
```

Verified: exact on 82/82 solved keys for levels 4–8; 81/82 at level 3.

For **#135**: `S₃=31, S₄=3, S₅=1, γ₅=2, γ₄=0, δ₄=4` — all deterministic.

---

## 4. Blind hunt pipeline

```mermaid
flowchart TB
    subgraph P0["Phase 0 — Anchors (free)"]
        N2["N = 135"]
        ANC["Compute S₃…S₈, γ₅, γ₄, δ₄ from N"]
        N2 --> ANC
    end

    subgraph P1["Phase 1 — R₂ hypothesis"]
        FUSED["FUSED R₂ ≈ 31,341"]
        TRAIL["TRAILING R₂ = 32,003 (Tier II metadata)"]
        WIN["±1–5% window around FUSED"]
        ANC --> FUSED
        ANC --> TRAIL
        FUSED --> WIN
    end

    subgraph P2["Phase 2 — Δ₂ enumeration"]
        C2loop["For each (R₂, C₂)"]
        FEAS["Feasible Δ₂ where R₁ lies in puzzle range"]
        HINTS["Strategic Δ₂ hints"]
        WIN --> C2loop
        C2loop --> FEAS
        FEAS --> HINTS
    end

    subgraph P3["Phase 3 — D₁ kangaroo"]
        SLOT["GPU slot: (R₂, C₂, Δ₂, C₁) + D₁ interval"]
        KANG["Pollard kangaroo on pubkey Q"]
        HINTS --> SLOT
        SLOT --> KANG
    end

    subgraph OUT["Output"]
        KEY["k = R₁³ + C₁·R₁² + D₁"]
        KANG --> KEY
    end
```

---

## 5. Reconstruction (known key)

```mermaid
flowchart BT
    S5["S₅, γ₅, δ₅"]
    S4["S₄ = S₅³ + γ₅·S₅² + δ₅"]
    S3["S₃ = S₄³ + γ₄·S₄² + δ₄"]
    R2["R₂ = S₃³ + γ₃·S₃² + δ₃"]
    R1["R₁ = R₂³ + C₂·R₂² + Δ₂"]
    K["k  = R₁³ + C₁·R₁² + D₁"]

    S5 --> S4 --> S3 --> R2 --> R1 --> K
```

---

## 6. Search-space view

```
                    ENTROPY ~ (N−1) bits for puzzle #N
    ┌─────────────────────────────────────────────────────────┐
    │  Full key space: 2^(N-1)                                │
    └─────────────────────────────────────────────────────────┘
                              │
         Phase 1 narrows R₂   │  ~10³ candidates (FUSED ± window)
                              ▼
    ┌─────────────────────────────────────────────────────────┐
    │  R₂ band: R₂ = S₃³ + γ₃·S₃² + δ₃   (δ₃ ∈ [0, S₃²))     │
    └─────────────────────────────────────────────────────────┘
                              │
         Phase 2 narrows Δ₂   │  strategic hints, not full R₂²
                              ▼
    ┌─────────────────────────────────────────────────────────┐
    │  Feasible R₁ in puzzle range [2^(N-2), 2^(N-1))         │
    └─────────────────────────────────────────────────────────┘
                              │
         Phase 3 kangaroo     │  D₁ ∈ [0, R₁²)  →  ~2^47 ops/slot
                              ▼
    ┌─────────────────────────────────────────────────────────┐
    │  k = R₁³ + C₁·R₁² + D₁                                  │
    └─────────────────────────────────────────────────────────┘
```

Deeper `decompose_remainder()` on D₁ or Δ₂ reorganizes coordinates but does not
reduce total entropy (`analyze_deeper_decomposition_limits.py`).

---

## 7. Evidence tiers

```mermaid
flowchart LR
    subgraph T1["Tier I — structural identity"]
        D1a["decompose_full() round-trip"]
        ANC2["Anchor tower S₃…S₈ from N"]
    end

    subgraph T2["Tier II — heuristics"]
        F2["FUSED R₂ predictors"]
        TR["TRAILING metadata chain"]
    end

    subgraph T3["Tier III — falsified"]
        WCT["Wrapped CT at N≥105"]
    end

    T1 --> T2
    T2 --> T3
```

---

## Quick reference

| Piece | Role |
|-------|------|
| Cubic tower | Exact re-encoding of `k` into nested `(R, C, remainder)` triples |
| Anchor tower | `S_L = ⌊2^((N−1)/3^L)⌋` from puzzle number alone |
| Undecomposed remainders | D₁, Δ₂, δ₃…δ₈ — hunt coordinates or fixed bands |
| Phase 1 | Guess R₂ via FUSED + metadata |
| Phase 2 | Feasible Δ₂ → R₁ |
| Phase 3 | Kangaroo over D₁ |
| `decompose_remainder` | Optional further split; bijective, no search shrink |
