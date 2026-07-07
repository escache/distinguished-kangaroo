# Puzzle #135 — C-Theory vs GLV side-by-side

## Target

- Range: `[2^134, 2^135)`
- Pubkey-known → Phase 3 kangaroo on `Q = P − (R1³ + C1·R1²)·G`

## Two decomposition layers (do not confuse names)

| Layer | What it splits | #135 role |
|-------|----------------|-----------|
| **C-Theory** | Private key into cubic hierarchy | **Search** — find R2,C2,Δ2,C1,D1 |
| **GLV** | Scalar mod n for EC mul | **Speed** — faster `d·G` inside kangaroo |

## Phase 1 anchors

| Metric | Value |
|--------|-------|
| FUSED R2 | 31,341.0 |
| ±1% window | 31,028 – 31,654 |
| TRAILING R2 | 32,003 (C2=0, Δ2=55,703,163) |
| TRAILING R1 (metadata) | 32,777,272,567,190 |
| Classical kangaroo | ~2^67.5 ops |
| Wrapped phase 3 (est.) | ~2^28.9 ops |

## Candidate chains

### TRAILING (R2=32,003, C2=0, Δ2=55,703,163)

**C-Theory chain (search parameters):**

```
R2 = 32,003   C2 = 0   Δ2 = 55,703,163
R1 = R2³ + C2·R2² + Δ2 = 32,777,272,567,190  (45 bits)
C1 = 2
k  = R1³ + C1·R1² + D1
     base (D1=0) = 35,214,249,571,481,965,564,828,501,957,756,871,951,200  (135 bits)
D1 ∈ [0, 1,074,349,596,943,866,133,064,496,099]  (1,074,349,596,943,866,133,064,496,100 values, ~2^89.8)
```

- Wrapped CT span ≈ 61,654,049,698,884,390 → kangaroo ~2^28.9 ops/slot
- Q target prefix: `0359b128616d4ecd0ecc…`

**GLV on representative k (mid-D1) — EC speed layer only:**

- k_mid ≈ 2^135 bits
- GLV halves: r1 ≈ 126b, r2 ≈ 127b
- Does **not** tell you R2 or Δ2 — unrelated to C-Theory R1/R2

### FUSED seed (R2=31,341, C2=0, Δ2=0)

**C-Theory chain (search parameters):**

```
R2 = 31,341   C2 = 0   Δ2 = 0
R1 = R2³ + C2·R2² + Δ2 = 30,784,956,784,821  (45 bits)
C1 = 0
k  = R1³ + C1·R1² + D1
     base (D1=0) = 29,175,321,119,618,563,918,352,687,662,073,213,819,661  (135 bits)
D1 ∈ [0, 947,713,564,243,296,521,696,002,040]  (947,713,564,243,296,521,696,002,041 values, ~2^89.6)
```

- Wrapped CT span ≈ 57,906,503,712,248,301 → kangaroo ~2^28.9 ops/slot
- Q target prefix: `0292144ec0da2b4d9f7f…`

**GLV on representative k (mid-D1) — EC speed layer only:**

- k_mid ≈ 2^135 bits
- GLV halves: r1 ≈ 128b, r2 ≈ 126b
- Does **not** tell you R2 or Δ2 — unrelated to C-Theory R1/R2

### FUSED + C2=2 (R2=31,341, C2=2, Δ2=0)

**C-Theory chain (search parameters):**

```
R2 = 31,341   C2 = 2   Δ2 = 0
R1 = R2³ + C2·R2² + Δ2 = 30,786,921,301,383  (45 bits)
C1 = 2
k  = R1³ + C1·R1² + D1
     base (D1=0) = 29,180,906,873,034,495,120,345,990,937,584,407,774,265  (135 bits)
D1 ∈ [0, 947,834,523,217,550,314,317,712,688]  (947,834,523,217,550,314,317,712,689 values, ~2^89.6)
```

- Wrapped CT span ≈ 57,910,198,967,901,423 → kangaroo ~2^28.9 ops/slot
- Q target prefix: `03e9f00cd6dffa65029e…`

**GLV on representative k (mid-D1) — EC speed layer only:**

- k_mid ≈ 2^135 bits
- GLV halves: r1 ≈ 128b, r2 ≈ 126b
- Does **not** tell you R2 or Δ2 — unrelated to C-Theory R1/R2

## Verification (TRAILING metadata)

TRAILING_138 decomposes to R2=32,003, not the puzzle key.
Reconstruct check: R1 = 32,777,272,567,190 = 32,777,272,567,190? True

## Run

```bash
python3 analyze_puzzle135_sidebyside.py -o output/puzzle135_sidebyside.md
python3 benchmark_cpu_ec.py   # GLV scalar_mul speedup (python backend)
```