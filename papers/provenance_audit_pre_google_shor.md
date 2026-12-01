# A Provenance Audit of Pre-March-2026 Quantum-Algorithm Claims in a ChatGPT Export and the Distinguished-Kangaroo Repository

## Abstract

This paper audits a downloaded ChatGPT export and the local `distinguished-kangaroo` repository for evidence of an earlier fast, low-qubit Shor-type algorithm relevant to Bitcoin. The audit was motivated by a recollection that a circuit mapping, binary sequences, and complex encoded strings had been posted in the chats. The evidence supports several earlier conceptual artifacts: a phased quantum-state model, a proposed networked-qubit error-correction idea, a four-qubit stabilizer snippet, and a classical 5×3 sequence/movement map with binary, ASCII, XOR, and hexadecimal transformations. It does not, however, contain a pre-March-2026, gate-level Shor circuit for the secp256k1 discrete-log problem, a reproducible low-qubit resource estimate, or a validated attack on Bitcoin keys. The local repository’s later Shor-related implementation is also technically distinct from a secp256k1 attack and is dated after the public Google preprint used as the chronology boundary. The result is therefore a provenance finding—not a priority claim or proof of a faster algorithm.

## 1. Research question and scope

The question is whether the supplied ChatGPT logs and local repository contain evidence that, before the relevant Google publication, the author had already specified or demonstrated a substantially faster Shor-style algorithm with unusually low qubit requirements, especially for Bitcoin’s elliptic-curve cryptography. A secondary question is whether a remembered “circuit mapping” appears in the logs.

The audit covers the complete supplied export at the message level, not merely conversation creation dates, and the checked-out `distinguished-kangaroo` repository and its local archive. It distinguishes:

1. a concept or conjecture;
2. a mathematical specification;
3. executable code;
4. a benchmark or resource estimate; and
5. an independently reproducible cryptanalytic result.

## 2. Materials and chronology

The audit used a locally downloaded ChatGPT export and a local repository
archive. Their exact filenames, hashes, and internal conversation identifiers
are retained in a private evidence manifest and are intentionally omitted from
this public-facing version.

For the chronology boundary, this audit uses the Google preprint *Securing Elliptic Curve Cryptocurrencies against Quantum Vulnerabilities: Resource Estimates and Mitigations*, submitted to arXiv on 30 March 2026 at 17:59 UTC. It reports resource estimates in the approximate range of 1,200–1,450 logical qubits and tens of millions of Toffoli gates under its stated assumptions ([arXiv:2603.28846](https://arxiv.org/abs/2603.28846); [Google Research](https://research.google/pubs/securing-elliptic-curve-cryptocurrencies-against-quantum-vulnerabilities-resource-estimates-and-mitigations-2/)). This date is a comparison point, not a claim that the Google work is the first relevant work in the field.

Important repository dates are later: PR #7 (autonomous Shor simulation) and PR #59 (a circuit resource-report command) are dated June–July 2026; PR #60 (a 256-bit circuit builder) was created in July 2026 and remained open in the inspected metadata.

## 3. Method

Every conversation was searched for terms associated with a circuit or quantum cryptanalysis: `circuit`, `mapping`, `qiskit`, `OpenQASM`, `qreg`, `Toffoli`, `oracle`, `ancilla`, `Shor`, `modular multiplication`, `ECDLP`, and related terms. Candidate conversations were then read in context. Individual message timestamps were used because some conversations were created earlier but contain later messages. Repository source, wiki material, pull-request metadata, and tests were inspected separately.

The audit treats text pasted by the account holder from an earlier generated
document as evidence that the text existed in the account, but not as
independent evidence that the mathematical claims were implemented or
experimentally established. Statements identified as assistant-generated are
reported as part of the record, not as statements by the author.

## 4. Findings from the pre-boundary logs

### 4.1 Phased quantum-state model (1 February 2025)

The conversation titled “Quantum State Transition Model” contains equations of the form

\[
Q_1(n)=2^n+\Phi(n)+\Psi(n),
\]

with phase ranges such as “Base Evolution,” “Group Formation,” “Complex Pattern,” and “Mature Pattern.” It also contains illustrative bit-string transitions and placeholders such as `coherence(n)`, `entanglement(n)`, `quantum_matrix(n)`, and `phase_adjustment(n)`.

The accompanying generated prose reports improvements under amplitude damping and phase-flip noise. No code, raw data, noise parameters, baseline implementation, unitary operator, or independently rerunnable experiment is supplied. The document itself describes the examples as illustrative and places hardware implementation and further simulation in future work. References to “Shor” in this material concern explanatory context and, in places, Shor’s error-correcting code—not a factoring or elliptic-curve discrete-log circuit.

### 4.2 Quantum sequence transformation (1 February 2025)

This related conversation presents another generic phased state-transition model and mentions Shor and Grover while explaining quantum algorithms. It supplies no register layout, modular-arithmetic oracle, inverse Fourier transform, measurement procedure, or resource accounting. It is a conceptual model, not a Shor implementation.

### 4.3 The remembered circuit/sequence mapping (22 February 2025)

The conversation titled “Elliptic Curve Signatures” contains the strongest match for the remembered mapping. It includes a 5×3 grid movement pattern:

```text
→ ↓ → → ↓ → ↓ →
```

and a sequence presented as:

```text
1 → 3 → 7 → 8 → 15 → 31 → 4c → e0
```

with a second grid-like expansion:

```text
01 → 03 → 07 → 08 → 15
↓
31 → 4c → e0 → 1d3
↓
202 → 483 → a7b
```

The same material discusses binary and ASCII layers, XOR keys (including 67, 12, and 247), hexadecimal transformations, and terms described as roughly 66 bits. This is a classical sequence/navigation and encoding hypothesis. It is not a gate-by-gate quantum circuit: it defines no qubit registers, gate sequence, unitary matrix, modular point-addition oracle, ancilla uncomputation, measurement rule, or error-correction schedule. The exact search found no pre-boundary user-authored Qiskit/OpenQASM or Toffoli circuit associated with this map.

### 4.4 Four-qubit stabilizer snippet (10 February 2025)

“Transaction Parsing Fix” contains the claimed stabilizers

\[
S=\langle X_1X_2X_3X_4,\; Z_1Z_2Z_3Z_4\rangle
\]

and labels the code distance as 2, protected dimension as one logical qubit, and “quantum security level” as 33.5 qubits. Two independent stabilizer generators on four physical qubits ordinarily leave \(k=4-2=2\) logical qubits, unless an additional independent stabilizer or constraint is specified. The 33.5 figure is interpretable as a square-root search exponent for a 67-bit classical search space, not as a physical or logical-qubit requirement. The snippet contains no Shor oracle or elliptic-curve circuit.

### 4.5 Networked-qubit error-correction concept (1 June 2025)

In “Quantum Computing and Bitcoin,” the user discusses using interconnected qubits within quantum-time constraints to improve error correction and relates this to the cost of applying Shor to Bitcoin’s ECDSA. This is the clearest pre-boundary architecture-level idea. It lacks a network topology, syndrome-extraction protocol, noise model, threshold calculation, logical-cycle budget, point-addition circuit, or benchmark. It should be cited as an architectural hypothesis, not as a demonstrated algorithm.

### 4.6 Classical factoring benchmark (9 July 2025)

“Fast Even Factorization” reports factoring even integers over small ranges in seconds or tens of seconds, with later discussion of microsecond-scale optimized runs. The assistant correctly notes that factoring even numbers is trivial after removing powers of two and that small-range classical benchmarks do not bear on Shor’s algorithm or secp256k1 ECDLP. This is useful negative control evidence: it is a classical benchmark, not a quantum cryptanalytic result.

### 4.7 Other older material

The “Coding 200 bits to 1” conversation discusses parity, XOR, and majority functions and correctly observes that arbitrary lossless compression from 200 bits to one bit is impossible. “Quantum Numbers Overview” is a generic discussion of qubit states and energy levels. The “100 TKeys/s Computing Power” thread contains pre-boundary statements that ordinary ECC key recovery is difficult and that no known efficient classical method is available; later Shor-related messages in that same conversation are dated after the boundary and must not be backdated.

## 5. Findings from the repository

The repository’s `shor_sim` code is not a complete quantum attack on Bitcoin:

* `core.py` implements classical baby-step/giant-step, Brent, and kangaroo-style routines for small semiprimes or related toy problems.
* `bitcoin.py` derives a new semiprime from an already-known private key using SHA-256 labels such as `:lo` and `:hi`. Factoring that derived semiprime cannot recover the original private key; the construction starts with the answer.
* `circuit.py` advertises controlled modular multiplication, but its permutation helper emits only CNOT-style operations conditioned by a phase/control qubit. It does not implement a reversible modular multiplier with the necessary work-register control, arithmetic, uncomputation, and correctness proof. Existing tests check that gates or QASM are nonempty, not that the unitary performs modular multiplication.
* `build_shor_circuit` allocates approximately \(3b\) qubits (counting, work, and control structure), or 768 for \(b=256\), while the estimator reports \(2b+\lceil\log_2 b\rceil=520\) logical qubits. These are inconsistent models. The physical estimate also omits routing and magic-state-factory overhead while assuming parallel factories in the runtime.
* The wiki explicitly characterizes the known-key semiprime branch as a resource-scale analogy rather than a secp256k1 attack.

Thus, the later repository artifacts are valuable prototypes or teaching experiments, but they do not establish a low-qubit Bitcoin Shor algorithm.

## 5.1 Prior-art context

The technical baseline predates the chronology boundary by many years. Roetteler, Naehrig, Svore, and Lauter gave explicit reversible elliptic-curve point-addition circuits and resource estimates for prime-field ECDLP in 2017, including a stated qubit and Toffoli bound ([arXiv:1706.06752](https://arxiv.org/abs/1706.06752)). Garn and Kan published further exact logical and physical resource estimates for binary-field ECDLP in March 2025, including nearest-neighbor and photonic architectures ([arXiv:2503.02984](https://arxiv.org/abs/2503.02984)). Consequently, generic ideas such as reversible arithmetic, error correction, network connectivity, sequence transformations, or “low-qubit Shor” are not novel by themselves. Any novelty would have to reside in a precisely specified construction that improves a relevant baseline under comparable assumptions.

## 5.2 Newly reviewed `Curve_34.pdf`

The PDF titled *Breaking Toy-Size Elliptic Curves with a Hybrid Quantum--Classical Simulator* is dated 3 September 2026. It reports a Python hybrid simulator recovering discrete logarithms on randomly generated prime-field curves up to 34 bits, with a mean 34-bit runtime of 1,166 ms and approximately 0.72 million simulated quantum gates. The workflow uses iterative semiclassical phase estimation, classical BSGS fallback, and a Pollard-$\lambda$ fallback disabled by default. It reports 21 successful breaks out of 25 attempts; failures occurred when the BSGS memory cap and phase-estimation rounds were insufficient.

This is stronger evidence of a reproducible toy-scale implementation than the earlier chat snippets, but it is not evidence of a pre-boundary result. The PDF explicitly limits the demonstration to toy parameters and says that beyond roughly 48 bits the quantum simulation becomes illustrative. Its implementation description allocates $q=2m$ logical work qubits plus $m$ control qubits, so the stated register model is approximately $3m$, not a sublinear or cryptographically small qubit count. The document contains a high-level algorithm listing and gate-count accounting, not a complete published secp256k1 point-addition circuit or a security-relevant attack.

## 6. Claim classification

| Claim | Evidence status | Reason |
|---|---|---|
| Earlier conceptual work on quantum states and error correction existed | Supported as provenance | Dated chat text exists, including equations and an architecture concept |
| A 5×3 sequence/movement “mapping” was posted | Supported as provenance | The exact map and binary/hex/XOR discussion are present in the 22 February 2025 conversation |
| The mapping is a Shor circuit | Not supported | No quantum registers, gates, oracle, unitary, or measurement specification |
| A four-qubit code gives the stated one-qubit/33.5-qubit result | Internally inconsistent | Stabilizer count and interpretation of “33.5 qubits” do not match the supplied notation |
| A faster, lower-qubit secp256k1 Shor algorithm was demonstrated before 30 March 2026 | Not established | No reproducible circuit, resource derivation, implementation, or cryptanalytic result was found |
| The repository’s later implementation proves such an algorithm | False as stated | It is post-boundary, partly classical/toy, and its circuit/resource models are incomplete or inconsistent |

## 7. What would be required to turn the priority hypothesis into a technical claim?

The strongest surviving priority evidence is the dated conceptual record. To support a technical priority claim, preserve the original export and hashes, publish the exact original files or commits with immutable timestamps, and locate any external contemporaneous post (for example, a public repository commit, signed release, archived web page, dated paper draft, or third-party witness). For the algorithm itself, provide a complete reversible circuit or a formal circuit family, prove that its oracle implements secp256k1 group operations, give logical-qubit and non-Clifford-gate counts with explicit error-correction assumptions, and report a reproducible simulator or hardware experiment. A sequence map or encoded string can be an input to such a construction, but it is not a cryptanalytic proof by itself.

## 8. Conclusion

The second-pass audit did find the likely remembered “mapping”: the 5×3 movement and hexadecimal sequence map in the February 2025 elliptic-curve discussion. It also found an earlier networked-qubit error-correction concept and a stabilizer-code sketch. These materials may be important evidence of prior ideas, but they are not a gate-level Shor circuit and do not substantiate a faster low-qubit attack on Bitcoin. The defensible conclusion is narrower and stronger: the logs document pre-boundary conceptual exploration and classical encoding hypotheses; they do not, on the evidence presently available, document a reproducible pre-boundary quantum algorithm that beats the later resource estimates.

## 9. Public-release recommendation

The paper can be shared publicly as a provenance audit or research note if it is labeled as such. It should not be advertised as proof that a faster Shor algorithm was invented. Before release, retain the exact export and hashes privately, separate assistant-generated text from the author’s own statements, identify conjectures as conjectures, and include the bounded-search disclaimer. A public repository or preprint can contain the audit and selected, non-sensitive excerpts; the full chat export should not be uploaded unless all participants’ privacy and platform terms have been considered. A technical priority claim should wait until a complete circuit/specification, comparison against the 2017 and 2025 baselines, and an independently reproducible resource calculation are available.

## Appendix A. Anonymized local records

The public version identifies records by title and date only. A private
crosswalk from these labels to export conversation identifiers is retained in
the evidence manifest and can be supplied to a reviewer under controlled
access.

* “Quantum State Transition Model,” 1 February 2025.
* “Quantum Sequence Transformation,” 1 February 2025.
* “Transaction Parsing Fix,” 10 February 2025.
* “Elliptic Curve Signatures,” 22 February 2025.
* “Quantum Computing and Bitcoin,” 1 June 2025.
* “Fast Even Factorization,” 9 July 2025.

## Appendix B. Reproducibility note

This paper reports an evidence audit of the files available locally at the time of inspection. It does not claim that an item absent from this export never existed elsewhere. It also does not treat assistant-generated prose, unexecuted code, or an editable chat export as independent proof of priority. Before publication, the authors should obtain consent for any quoted private material and remove secrets, wallet data, personal identifiers, and unpublished third-party content.

## Appendix C. Pre-release checklist

* Confirm that every quoted passage is either authored by the account holder or clearly labeled as assistant-generated.
* Remove private identifiers, raw export files, wallet addresses, private keys, access tokens, and third-party personal information.
* Keep the original export, hashes, and identifier crosswalk offline or in restricted storage.
* Use “provenance audit,” “conceptual hypothesis,” or “research note” in the title and abstract; do not use “proof of priority” or “faster Shor algorithm.”
* Have a quantum-cryptography researcher review the stabilizer arithmetic, circuit claims, and comparison with prior resource estimates.
* Publish a version number and date, and preserve the exact public artifact so later edits are distinguishable.

## References

1. M. Roetteler, M. Naehrig, K. M. Svore, and K. Lauter, “Quantum resource estimates for computing elliptic curve discrete logarithms,” arXiv:1706.06752, 2017. https://arxiv.org/abs/1706.06752
2. M. Garn and A. Kan, “Quantum resource estimates for computing binary elliptic curve discrete logarithms,” arXiv:2503.02984, 2025. https://arxiv.org/abs/2503.02984
3. R. Babbush et al., “Securing Elliptic Curve Cryptocurrencies against Quantum Vulnerabilities: Resource Estimates and Mitigations,” arXiv:2603.28846, 2026. https://arxiv.org/abs/2603.28846
