# Review of `omp-session-2026-09-12T20-54-51-972Z_01a09766-cd44-71d2-9e73-ebdad0936baf.html`

The session is an abandoned Puzzle 71 investigation, not a successful recovery.
It starts from the premise that a public key might be available, but the later
on-chain checks conclude that Puzzle 71 is P2PKH-funded and its public key is
not exposed. The proposed free-hardware fleet was therefore not an executable
shortcut, and the session did not establish controlled infrastructure.

The temporary scanner shown in the session is not evidence of a working search:

- the initial HASH160 implementation was wrong;
- the first field-arithmetic and point-addition versions contained multiple bugs;
- the CLI hex parser mishandled `0x` values;
- the Jacobian walk failed from the first addition (`k=2`), even though isolated
  public-key tests passed;
- the session ended while debugging that failure.

Conclusion: preserve the HTML as an audit artifact, but do not use its
intermediate candidates, performance claims, or scanner output to infer a key
or a Puzzle 140 relationship.

