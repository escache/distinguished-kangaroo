# Autonomous optimization-agent plan

## Objective

Continuously improve the **measured classical simulation workflow** while
preserving reproducibility and preventing performance claims from outrunning
evidence. The agent is not a quantum algorithm inventor and must not use
cryptographic targets outside generated semiprime experiments.

## Control loop

1. Create a deterministic bounded experiment from a policy and cycle seed.
2. Run the existing `self_improving_shor` engine with method and order-step
   tuning enabled.
3. Summarize per-method attempt count, mean time, success estimate, selected
   method, and resource-model range.
4. Diagnose one next action:
   - collect another sample when a candidate has insufficient observations;
   - explore an unmeasured feasible method;
   - scale bit length only when observed runtime is below the policy threshold;
   - investigate parallel scheduling only when runtime is high enough to justify
     its overhead;
   - stop on a stable plateau.
5. Append an immutable JSONL observation. Never change source code, benchmark
   baselines, or policy values automatically.

## Safety and scientific controls

- Generated semiprimes only; no ECDLP/private-key/puzzle recovery path.
- Fixed seed derivation (`base_seed + cycle`) and explicit finite bounds.
- A cycle’s timing is machine- and configuration-specific.
- An observed win is a candidate improvement, not a general complexity claim.
- Source changes require a separate human-reviewed hypothesis, implementation,
  benchmark, and test run.

## Exit conditions

- The configured number of cycles is exhausted.
- The underlying loop reports convergence.
- The agent reaches a stable selected method with enough observations and the
  configured bit cap; it reports a plateau rather than continuing indefinitely.

## Operating mode

Run manually or schedule `python3 -m shor_sim.cli optimize ...`. The command
is bounded by `--cycles`, `--gens-per-cycle`, and `--max-bits`, and writes a
JSONL evidence ledger only when `--ledger` is supplied.
