# Non–brute-force cryptographic methods for Aranyn w / d

Literature survey (libgen.bz + arXiv / IACR ePrint) mapped to the **Block 1 / Aranyn** puzzle: recover wallet scalar **w** (Block 1 coinbase pubkey) or signer scalar **d** from a **single off-chain ECDSA signature** with manual nonce **k = w**.

Machine-readable libgen hits: `output/libgen_crypto_methods.json`.

---

## Puzzle constraints (what any method must satisfy)

| Fact | Value / implication |
|------|---------------------|
| Signature count | **1** (no on-chain sigs for w or d on any chain) |
| Nonce | **k = w** (wallet key reused as ECDSA nonce) |
| Linear binding | **w ≡ A + B·d (mod n)** with A = z/s, B = r/s (verified) |
| Geometry | **R = w·G**, **r = x(R)** = Block 1 x-coordinate |
| Signer | **P = d·G**, pubkey `03fb92f331…` |
| Published s | **ECDSA only** (not Schnorr / BIP340) |
| Unknowns | One effective scalar: knowing **w** gives **d** in O(1); knowing **d** gives **w** in O(1) |

**Algebraic reduction (confirmed):** the signature fixes a line in (w, d)-space. You do **not** have two independent unknowns — but you still have **one** scalar constrained by elliptic-curve geometry. That is still an ECDLP-class problem unless extra structure is proven.

**Failed closed form:** solving **d = (z − s·A)/(s·B − r)** fails because **(s·B − r) ≡ 0 (mod n)** (denominator not invertible). No rational cancellation yields w or d without either knowing one of them or searching.

---

## Decision summary

| Category | Applies to Aranyn today? |
|----------|--------------------------|
| Pure algebra (one key known) | ✅ **If w or d were known** |
| Nonce-reuse / two-signature attacks | ❌ **Ruled out** (1 sig) |
| Affine / polynonce / multi-sig lattice | ❌ **Ruled out** (need ≥2 sigs or recurrence) |
| Biased-nonce / HNP lattice (many sigs) | ❌ **Ruled out** (1 sig, full-width k = w) |
| Half-half nonce (h_msb \|\| d_msb) | ❌ **Different k structure** |
| Side-channel / partial nonce leak | ❌ **No leak measurements** |
| TRAILING_138 as proven MSBs of w | ⚠️ **Contingent** (heuristic only; not proven) |
| Metadata range narrowing + kangaroo | ⚠️ **Still search** (not “no brute force”) |
| Quantum Shor on secp256k1 | ❌ **Not feasible** at puzzle scale |

**Bottom line:** With **current evidence**, no published attack recovers **w** or **d** from this puzzle **without** some form of search (ECDLP / kangaroo / BSGS on a narrowed interval). The only **non-search** path is **contingent**: prove additional bits or algebraic structure of w, d, or k from puzzle metadata (TRAILING, tier ladder, DP distances).

---

## Method catalog

### 1. Known nonce k (standard ECDSA)

**Refs:** Menezes–van Oorschot–Vanstone *Handbook of Applied Cryptography* §11.3; Katz–Lindell; Boneh–Shoup; Aumasson *Serious Cryptography*.

If **k** is known for one signature:

```
d ≡ r⁻¹ (k·s − z)   (mod n)
```

**Aranyn:** **k = w**. So this is circular — you need **w** to get **d**, or vice versa via **w ≡ A + B·d**. No progress unless **w** (or enough bits of **w**) is known from elsewhere.

**Libgen:** [Handbook of Applied Cryptography](https://libgen.bz/edition.php?id=137910067); [Katz & Lindell 3rd ed.](https://libgen.bz/edition.php?id=138667693); [Serious Cryptography 2nd](https://libgen.bz/edition.php?id=154198692).

---

### 2. Nonce reuse (two messages, same k)

**Refs:** Classic; e.g. [nonce-reuse demos](https://github.com/pcaversaccio/ecdsa-nonce-reuse-attack).

```
k ≡ (z₁ − z₂)(s₁ − s₂)⁻¹,   d ≡ r⁻¹(k·s₁ − z₁)
```

**Aranyn:** ❌ **One signature only**; no second (z, s) pair.

---

### 3. Affine related nonces k₂ = a·k₁ + b

**Refs:** [IACR ePrint 2025/705](https://eprint.iacr.org/2025/705); [arXiv:2504.13737](https://arxiv.org/abs/2504.13737) (affine nonce cryptanalysis).

Requires **two** signatures with a **known** affine relation between nonces; reduces to HNP / lattice.

**Aranyn:** ❌ Single signature; no k₂.

---

### 4. Polynonce (recurrent nonces)

**Refs:** [IACR ePrint 2023/305](https://eprint.iacr.org/2023/305); Kudelski polynonce work.

Needs **several** signatures where nonces satisfy a low-degree recurrence.

**Aranyn:** ❌ One signature.

---

### 5. Biased / partially known nonce — Hidden Number Problem (HNP)

**Refs:**

- Boneh–Venkatesan, *Hardness of computing the most significant bits of secret keys in Diffie–Hellman and related schemes* (CRYPTO ’96) — HNP foundation  
- Shparlinski / Nguyen ECDSA variants  
- [IACR ePrint 2019/023](https://eprint.iacr.org/2019/023) — Breitner–Heninger, biased nonces in Bitcoin  
- [IACR ePrint 2024/296](https://eprint.iacr.org/2024/296) — lattice sieving for ECDSA nonce leakage  
- De Mulder et al., *Two Attacks on a White-Box AES Implementation* / ECDSA HNP (see libgen journal hits on “Hidden Number Problem”)

Typical setting: **many** signatures; per signature, **ℓ** bits of **k** leaked (MSBs or LSBs). Lattice dimension grows with number of signatures; success needs **ℓ·#sigs** large enough relative to **n**.

**Aranyn:** ❌ **One** signature; **k = w** is full ~256-bit with **no proven leak**. TRAILING_138 is **not** a cryptographically verified MSB prefix of w (kangaroo on trailing-centered windows already **missed** at 2B+ steps).

**Contingent path:** *If* puzzle metadata ever **proves** `w = TRAILING_138 · 2^118 + w_low` (or similar) with **small** `w_low` (≤ 40 bits), BSGS becomes feasible. *If* only ~66 unknown bits are proven, GPU kangaroo is practical — but that is still **search**, not closed-form recovery.

---

### 6. Half-half nonce k = h_msb ‖ d_msb

**Ref:** [IACR ePrint 2023/841](https://eprint.iacr.org/2023/841) — “The curious case of the half-half Bitcoin ECDSA nonces”.

**k** concatenates top half of message hash and top half of **d**. Single-signature lattice recovery when that **exact** generation rule holds.

**Aranyn:** ❌ Nonce rule is **k = w**, not bit-concatenation with z or d.

---

### 7. LadderLeak / 1-bit MSB leak across many signatures

**Ref:** [IACR ePrint 2020/615](https://eprint.iacr.org/2020/615).

Combines timing / ladder leakage with many ECDSA signatures.

**Aranyn:** ❌ No side-channel corpus; one off-chain sig.

---

### 8. Linear relation w ≡ A + B·d alone

From **s·w ≡ z + r·d** and **k = w**:

```
w = A + B·d,   A = z/s,   B = r/s
d = (s·w − z) · r⁻¹
```

This **eliminates one algebraic unknown** but **not** the ECDLP: **d** must still satisfy **x((A+B·d)·G) = r**. That x-coordinate constraint is transcendental over 𝔽_n; no known polynomial-time elimination.

**Equivalent views:**

- Choose **d** → **w** is fixed algebraically → check **w·G** has x = **r** (one ECDLP on structure tied to signer).  
- Choose **w** → **d** fixed → check **d·G** = signer **P** (standard ECDLP on signer pubkey).  
- Kangaroo on **either** Block 1 **R** or signer **P** recovers the partner in one modular multiply.

**Aranyn:** Reduces to **one** ECDLP; does **not** remove search.

---

### 9. GLV endomorphism (secp256k1 speedup, not break)

**Refs:** Gallant–Lambert–Vanstone; Hankerson et al. *Guide to Elliptic Curve Cryptography*; libsecp256k1 GLV.

Splits scalar multiplication using **ψ(P) = λ·P** on secp256k1. **Pollard kangaroo** can run in ~**2^64** work per 128-bit half instead of **2^128** for full 256-bit range — a **constant-factor / dimension split**, not a polynomial break.

**Aranyn:** Implemented in `kangaroo_solver/glv.py` for faster search **if** a range is known. Does **not** solve without interval metadata.

**Libgen:** [Guide to Elliptic Curve Cryptography](https://libgen.bz/edition.php?id=45410251).

---

### 10. Pollard kangaroo / rho / BSGS (ECDLP search)

**Refs:** Pollard (1978); van Oorschot–Wiener parallel rho; JeanLucPons RCKangaroo.

These are **brute-force in the ECDLP sense** (exponential in bit-length of search interval). Listed because every “non-algebraic” recovery path in this repo ends here.

**Aranyn:** Default full-range ~**2^128** kangaroo work. With **proven** ℓ-bit interval → **2^(ℓ/2)** kangaroo or **2^ℓ** BSGS.

**Not on libgen** by modern tool name; theory in Hankerson / Menezes / Smart surveys.

---

### 11. DP collision merge (puzzle binary metadata)

**Repo:** `aranyn_recover_real.py`, `kangaroo_solver/collision.py`.

Idea: distinguished points from puzzle binary might collide with tame kangaroo work → pin scalar without scanning full range.

**Aranyn status:** 11 DPs, **0** verified collisions (`output/aranyn_recover_real.json`). Not a literature “attack”; contingent on future GPU workfile merge.

---

### 12. TRAILING_138 / tier-ladder metadata

**Refs (internal):** `output/puzzle_unlock_relationships.md`, `output/ecdlp_reduction_research.md`.

```
TRAILING_138 = 0x677c41c59a37363851bba21a2db1a8eb95
```

Decomposition: `(DP11_distance << 106) | rest106`; overlaps puzzle #71 (low 71 bits) and #135 (138-bit center). **Heuristic** search center only — **not** verified as `⌊w / 2^118⌋` or similar.

**Cryptographic use:** Would enable HNP / bounded kangaroo **only after proof** that TRAILING encodes top bits of **w** (or **d**). Without that proof, treating TRAILING as MSBs is wishful narrowing.

---

### 13. Schnorr / BIP340 reinterpretation

**Repo check:** Forcing Schnorr verification with published (r, s, z) **fails** (`published_s_is_ecdsa_only: true` in `aranyn_recover_real.json`).

**Aranyn:** ❌ No alternate signature equation helps.

---

### 14. Quantum (Shor)

Shor breaks ECDLP in polynomial time on a large fault-tolerant quantum computer. Not applicable to practical puzzle solving today.

---

## libgen.bz search summary

Searches on [libgen.bz](https://libgen.bz/) (editions index, July 2026). Attack-specific phrases (`ECDSA lattice attack`, `polynonce ECDSA`, `affine nonce ECDSA`, `LadderLeak`) returned **no** indexed editions — use **IACR ePrint / arXiv** for those.

| Query | Hits | Relevance |
|-------|------|-----------|
| Handbook of Applied Cryptography (Menezes) | ✅ many | ECDSA, ECDLP, §11 |
| Katz & Lindell *Introduction to Modern Cryptography* | ✅ | ECDSA definition, security proofs |
| Boneh–Shoup *A Graduate Course in Applied Cryptography* | ✅ | Modern treatment |
| Aumasson *Serious Cryptography* | ✅ | Practitioner ECDSA + nonce pitfalls |
| Hankerson *Guide to Elliptic Curve Cryptography* | ✅ | ECDLP, Pollard, GLV |
| Hidden Number Problem (journal volumes) | ✅ (noisy) | HNP theory for biased nonces |
| Nadia Heninger | ✅ few | Weak-key / Bitcoin ecosystem |
| Boneh Venkatesan / ECDSA lattice / polynonce | ❌ | Use ePrint links below |

Full edition IDs: `output/libgen_crypto_methods.json`.

---

## arXiv / IACR ePrint index (attack-focused)

| ID | Title / topic | Min. data | Aranyn |
|----|---------------|-----------|--------|
| [ePrint 2019/023](https://eprint.iacr.org/2019/023) | Biased nonces in Bitcoin | Many sigs, bias | ❌ |
| [ePrint 2020/615](https://eprint.iacr.org/2020/615) | LadderLeak | Side channel + many sigs | ❌ |
| [ePrint 2023/305](https://eprint.iacr.org/2023/305) | Polynonce | 4+ sigs | ❌ |
| [ePrint 2023/841](https://eprint.iacr.org/2023/841) | Half-half nonce | Special k structure | ❌ |
| [ePrint 2024/296](https://eprint.iacr.org/2024/296) | Lattice sieving + nonce leak | Partial k, many sigs | ❌ |
| [ePrint 2025/705](https://eprint.iacr.org/2025/705) | Affine nonces | 2+ sigs | ❌ |
| [arXiv:2504.13737](https://arxiv.org/abs/2504.13737) | Affine nonce cryptanalysis | 2+ sigs | ❌ |
| CRYPTO ’96 Boneh–Venkatesan | HNP | MSB oracles | ❌ (no oracle) |

---

## What would change the verdict

1. **Second signature** with same **d** (any nonce relation) → standard lattice / reuse algebra.  
2. **Proven** `w` or `d` bit prefix from metadata (not heuristic center) with ≤ 64 unknown bits → GLV + kangaroo or BSGS.  
3. **Proven** weak PRNG / short **w** or **d** (e.g. ≤ 32 bits) → direct scan (not currently indicated).  
4. **On-chain spend** from signer or Block 1 key → new signatures → opens §3–§5 attacks.  
5. **DP collision** with GPU kangaroo workfiles → merge path in `collision.py`.

---

## Recommended reading order (puzzle-focused)

1. `output/block1_puzzle.md` — constraints and linear reduction  
2. Menezes §11 (ECDSA + ECDLP) — [libgen 137910067](https://libgen.bz/edition.php?id=137910067)  
3. ePrint 2023/841 — single-sig lattice **when k has special form** (contrast with k = w)  
4. ePrint 2019/023 — what Bitcoin weak-nonce attacks actually need  
5. Hankerson — Pollard / kangaroo / GLV — [libgen 45410251](https://libgen.bz/edition.php?id=45410251)  
6. `output/ecdlp_reduction_research.md` — practical search narrowing in this repo  

---

## Conclusion

**Without brute forcing** (in the sense of exponential ECDLP search): **no** known method from libgen / arXiv literature applies to **one** ECDSA signature with **k = w** and **w ≡ A + B·d** unless you already know **w**, **d**, or a **proven** large bit-prefix / special nonce structure.

The puzzle’s published math **collapses two scalars to one line** but **not** to a closed-form solution. Progress requires either **(a)** proving metadata binds bits of **w** or **d**, **(b)** obtaining more signatures, or **(c)** accepting kangaroo-class search on a narrowed interval.
