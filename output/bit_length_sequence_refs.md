# Bit-length indexed sequence — literature references

**Scope:** Mathematical references for the sequence where binary representation length grows by one bit per index block (OEIS **A070939** family). This is **not** Bitcoin puzzle material.

---

## The sequence (definition)

| OEIS | Name | Formula (n ≥ 1 unless noted) |
|------|------|--------------------------------|
| **A070939** | Length of binary representation of n | `a(0)=1`; `a(n) = 1 + ⌊log₂ n⌋ = n.bit_length()` |
| **A029837** | Binary order of n (ceiling log₂) | `a(n) = ⌈log₂ n⌉`; offset 1 |
| **A083652** | Sum of binary lengths 0…n | partial sums of A070939 |
| **A001511** | 2-adic valuation v₂(n)+1 | Guy Steele **GS(4,2)**; companion to A070939 |
| **A135416** | Steele–Knuth GS(i,j) table | **A070939 = GS(4,4)** |

### Staircase structure (the “+1 bit per index block” pattern)

For **n > 1**, the value **n** appears exactly **2^(n−1)** times in A070939:

```
index:  0  1  2  3  4  5  6  7  8  9 10 11 12 13 14 15 16 ...
value:  1  1  2  2  3  3  3  3  4  4  4  4  4  4  4  4  5 ...
         └1┘ └─2─┘ └──4──┘ └────8────┘ └────────16────────┘
```

Equivalently: `a(2^m + k) = m + 1` for `m ≥ 0`, `0 ≤ k < 2^m`.

### Key identities

- `A029837(n+1) = A070939(n)` for n > 0 (A029837 is A070939 shifted by 1)
- `a(n) = A000120(n) + A023416(n)` (ones count + zeros count in binary)
- Generating function (Stephan / OEIS):  
  `G(x) = 1 + (1/(1−x)) · Σ_{k≥0} x^{2^k}`

---

## Primary literature chain (into the sequence)

### 1. Graham, Knuth, Patashnik — *Concrete Mathematics* (1989/1994)

**Why it matters:** Earliest standard textbook treatment of the bit-length function via floors/ceilings of lg n.

- **OEIS cites:** A029837 → p. **70** (notation); the bit-length derivation is **§3.2 Floor/Ceiling Applications, pp. 70–71**
- **Notation (p. 70):** `lg x` = binary logarithm log₂ x
- **Core result (pp. 70–71):** To write n > 0 in binary requires **⌈lg n⌉ + 1** bits (equivalently **⌈lg(n+1)⌉** bits, which also handles n = 0 as “zero bits”)
- Knuth’s `integer-length` in Lisp `(integer-length (1- n))` for A029837 is the same function family

**Libgen editions:**

| Edition ID | Title |
|------------|-------|
| [135920883](https://libgen.bz/edition.php?id=135920883) | Concrete Mathematics, 2nd ed. |
| [135855784](https://libgen.bz/edition.php?id=135855784) | Concrete Mathematics |
| [135857855](https://libgen.bz/edition.php?id=135857855) | Concrete Mathematics: A Foundation for Computer Science |

**Online:** [Archive.org full text](https://archive.org/stream/B-001-002-135/Addison%20Wesley%20-%20Knuth%20-%20Concrete%20Mathematics_djvu.txt) — see lines around §3.2 (search `lg 35`).

---

### 2. Everest, van der Poorten, Shparlinski, Ward — *Recurrence Sequences* (AMS 2003)

**Why it matters:** Names A070939 explicitly as the **“binary length sequence”** in the OEIS appendix.

- **OEIS A070939 reference:** “see esp. p. **255**”
- **Appendix (p. 255):** Index of OEIS sequences used in the book; entry:  
  `A070939, binary length sequence, 233`  
  (233 = page in the book where `ε_p(x)` / related material appears; see book index `ε_p(x), 233`)
- **AMS supplementary PDF:** [sequences from p. 255](https://www.ams.org/publications/authors/books/postpub/surv-104) (author page links to OEIS sequence list derived from the appendix)

**Libgen:**

| Edition ID | Title |
|------------|-------|
| [135788849](https://libgen.bz/edition.php?id=135788849) | Recurrence Sequences (AMS Surv. 104) |

---

### 3. Rawlins — *Compared to What?* (1992)

**Why it matters:** Algorithm-analysis textbook; OEIS cites pp. **108, 118** for A029837 (binary order / worst-case binary search cost).

- A029837 comment: “Worst-case cost of binary search” — same ⌈log₂ n⌉ structure
- Connects the sequence to **decision-tree height** and **⌈log₂ n⌉** comparisons

**Libgen:**

| Edition ID | Title |
|------------|-------|
| [136385444](https://libgen.bz/edition.php?id=136385444) | Compared to What?: An Introduction to the Analysis of Algorithms |

---

### 4. Ralf Stephan — *Divide-and-conquer generating functions I* (arXiv:math/0307027, 2003)

**Why it matters:** **Explicitly identifies A070939 as “binary length”** in a classification table of divide-and-conquer sequences.

- Table entry (type t4, α=1, c=1, d=1): **“binary length | A070939”**
- Recurrence from t4: `a_{2n} = α·a_n + c`, `a_{2n+1} = α·a_n + d` → with α=c=d=1 gives the standard bit-length recurrence
- Same paper classifies A001511 (v₂), A000120 (popcount), A023416 (zero count), Stern–Brocot, Thue–Morse, etc.
- Notes that only **⌈log₂ n⌉** terms of the g.f. sum are needed for coefficient n

**Access:** [arXiv:math/0307027](https://arxiv.org/abs/math/0307027) (not indexed on libgen; download from arXiv)

---

### 5. Lionel Levine — *Fractal sequences and restricted Nim* (Ars Combin. 80, 2006; arXiv:math/0409408)

**Why it matters:** Cited on A070939; connects **fractal/self-similar sequences** (Kimberling’s framework) to combinatorial games. Same g.f. structure `Σ x^{2^k}/(1−x)` appears in fractal-sequence literature.

**Access:** [arXiv:math/0409408](https://arxiv.org/abs/math/0409408) — **not found on libgen**

---

### 6. Hessami Pilehrood — *Vacca-Type Series…* (J. Integer Sequences 13, 2010, #10.7.3)

**Why it matters:** Cited on A070939; analytic series identities involving binary-length-type sums.

**Access:** [JIS article](https://cs.uwaterloo.ca/journals/JIS/VOL13/) — **not found on libgen**

---

### 7. Guy Steele (via Sloane, A135416, 2008)

**Why it matters:** Defines the **GS(i,j)** family of 36 divide-and-conquer sequences; **`A070939 = GS(4,4)`**, `A001511 = GS(4,2)`.

- Recurrence: `a[2n]` and `a[2n+1]` chosen from `{0,1,a[n],a[n]+1,2a[n],2a[n]+1}` per (i,j)
- Message from Steele and Knuth to Sloane, March 2008

**OEIS:** [A135416](https://oeis.org/A135416)

---

### 8. OEIS wiki — *Binary numeral system*

**Why it matters:** Canonical OEIS entry point listing A070939 with closed form:

> `1 + ⌊log₂ n⌋` for n ≥ 1

**URL:** [oeis.org/wiki/Binary_numeral_system](https://oeis.org/wiki/Binary_numeral_system)

---

### 9. Sloane integer-sequence references (general)

| Work | Libgen ID | Relevance |
|------|-----------|-----------|
| *A Handbook of Integer Sequences* (1973) | [129431734](https://libgen.bz/edition.php?id=129431734), [135781009](https://libgen.bz/edition.php?id=135781009) | Pre-OEIS sequence compendium |
| *The Encyclopedia of Integer Sequences* (1995) | [135889514](https://libgen.bz/edition.php?id=135889514) | Sloane & Plouffe; A070939 post-dates this |
| *The On-Line Encyclopedia of Integer Sequences* (book) | [153097635](https://libgen.bz/edition.php?id=153097635) | OEIS as published reference |

---

### 10. Related / cumulative-sum references (A083652)

| Source | Link / ID | Note |
|--------|-----------|------|
| Alfred Young (1903), *Proc. Roy. Soc.* | [libgen 27392218](https://libgen.bz/edition.php?id=27392218) | Formula for partial sums of bit lengths |
| Hwang, Janson, Tsai (2017) | [ACM TALG 13:4 #47](https://doi.org/10.1145/3127585) | Divide-and-conquer recurrences splitting at half |
| arXiv:2210.10968 | [link](https://arxiv.org/abs/2210.10968) | Periodic oscillations of divide-and-conquer recurrences |

---

### 11. Allouche & Shallit — *Automatic Sequences* (2003)

**Why it matters:** Stephan cites Allouche–Shallit for k-regular / divide-and-conquer binary sequences (A001511, popcount, etc.) in the same zoo as A070939.

**Libgen:** [135780783](https://libgen.bz/edition.php?id=135780783)

---

## libgen search summary

Searches run on [libgen.bz](https://libgen.bz/) (editions index). Full machine-readable results: `output/libgen_sequence_search.json`.

| Query | libgen hits | Notes |
|-------|-------------|-------|
| Recurrence Sequences Everest | ✅ 135788849 | Primary A070939 appendix source |
| Concrete Mathematics Knuth | ✅ 135920883+ | §3.2 bit-length derivation |
| Compared to What Rawlins | ✅ 136385444 | Binary search / ⌈log₂ n⌉ |
| Handbook / Encyclopedia of Integer Sequences | ✅ multiple | General sequence refs |
| On-Line Encyclopedia of Integer Sequences (book) | ✅ 153097635 | OEIS book |
| Allouche Shallit automatic sequences | ✅ 135780783 | Binary DC sequence zoo |
| integer-length | ⚠️ noisy | Mostly unrelated journal hits |
| divide-and-conquer Stephan | ❌ | Use arXiv |
| Fractal sequences Levine | ❌ | Use arXiv / Ars Combinatoria |
| Vacca-Type Series Hessami | ❌ | Use JIS |
| A070939 / A029837 / floor log2 | ❌ | Not indexed by A-number |

---

## Recommended reading order (sequence only)

1. **OEIS A070939** + **A029837** — definitions and cross-refs  
2. **Concrete Mathematics §3.2** (pp. 70–71) — `⌈lg n⌉ + 1` bit-length proof  
3. **Stephan arXiv:math/0307027** — table row “binary length → A070939”  
4. **Everest et al. appendix p. 255** — “binary length sequence” OEIS index  
5. **Rawlins pp. 108, 118** — binary search / ⌈log₂ n⌉ in algorithms  
6. **A135416 / Steele GS table** — GS(4,4) = A070939  
7. **Levine (2006)** — fractal-sequence connection (optional)

---

## What this is *not*

- Not the Bitcoin puzzle “puzzle #n has n-bit key” campaign (that's a separate application of the same bit-width idea)
- Not Pollard kangaroo / ECDLP literature (different “bit length” sense)
- Not libgen hits for `A070939` by A-number (OEIS IDs are not catalogued on libgen)
