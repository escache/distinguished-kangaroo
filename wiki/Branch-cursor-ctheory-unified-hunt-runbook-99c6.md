# `cursor/ctheory-unified-hunt-runbook-99c6` — contract-driven unified hunt stack

| | |
| --- | --- |
| Pull request | [#79 — Contract-driven C-Theory unified hunt runbook (#135)](https://github.com/escache/distinguished-kangaroo/pull/79) (draft) |
| Commits ahead of merge base | 6 |
| Behind `main` | 0 |
| Files changed | **105** (+15,892 / −1) |
| Last commit | 2026-07-30, Cursor Agent |

By far the largest unmerged change: a proposed re-architecture of the whole hunt
pipeline into a new package, plus a literature survey that is valuable on its own.

## The architecture it proposes

The PR states the intent as *"plans → kangaroo executes → agentflow enforces"*,
with a layering of **Rust base (~50×) → CUDA modules → package**, and PSCKangaroo
or RCKangaroo demoted to an optional bridge rather than the execution engine.

Nearly everything lands under a new `packages/ctheory-kangaroo/` tree that
duplicates and restructures `kangaroo_solver`:

| New subsystem | Contents |
| --- | --- |
| `kangaroo_solver/ctheory_stack/` | `hunt_slot.py`, `hunt_stack.py`, `tier_surface.py`, `bec_cert.py`, `cli_index.py`, `ports.py`, `shortcuts.py` — the contract layer |
| `kangaroo_solver/runtime/` | `base.py`, `modules.py`, `backends_rust.py`, `backends_cuda.py` — pluggable execution backends |
| `kangaroo_solver/executors/` | GPU-first slot executors |
| `slot_contract.py`, `tier_discipline.py`, `miss_ladder.py`, `pwsk_budget.py` | Contract, tier and budget enforcement |
| `rust/kangaroo_fast/` | A Rust base crate carried inside the package |
| `scripts/` | `gate_unified_hunt.py`, `compose_gpu_hunt_stack.py`, `allocate_pwsk_slot_budgets.py`, `ctheory_runtime_status.py` — mirrored at repo root as well |
| `tests/` | `test_unified_hunt.py`, `test_ctheory_stack_gpu.py`, `test_runtime_rust_base.py` |

## The `√W` shortcuts survey

`papers/snapshots/sqrt_w_shortcuts.md` (188 lines) is the part most worth reading
regardless of whether the architecture lands. It surveys arXiv and IACR ePrint for
interval discrete-log shortcuts and reports:

* multi-kangaroo constants around **1.71√W**
* Gaudry–Schost with negation around **1.36√W** in theory
* baby-step/giant-step memory tradeoffs
* this repository's herd measured at **2.08√W**

and finds **no classical `o(√W)` break**. The gap to the best published method is
a constant factor of at most about 1.5×, not an asymptotic improvement. That
result bounds how much any engineering effort on the hunt can possibly buy.

`papers/CTHEORY_CHEATSHEET.md` gets a 15-line update pointing at the survey.

## Landing considerations

This is the hardest branch to merge in the repository.

* **It is a fork, not a refactor.** `packages/ctheory-kangaroo/kangaroo_solver/`
  is a near-complete second copy of the live library. The repo already carries a
  vendored copy at `packages/cloud-gpu-solver/kangaroo_solver/`; landing this adds
  a third that will drift.
* **Scripts are duplicated** at both `packages/ctheory-kangaroo/scripts/` and the
  repository root.
* **The CUDA and Rust pieces are stubs plus foundations** per the commit messages
  ("Foundation: Rust kangaroo_fast base + CUDA module stubs"), so the promised
  ~50× is a design target, not a measurement.
* The three new test modules only cover the new tree.

A reasonable landing strategy is to split it: take
`papers/snapshots/sqrt_w_shortcuts.md` and the cheat-sheet update immediately,
then decide separately whether the package restructure replaces `kangaroo_solver/`
rather than sitting beside it.

## Related

* [Kangaroo and C-Theory](Kangaroo-and-C-Theory.md)
* [Evidence and claims](Evidence-and-Claims.md#claim-5--no-classical-ow-kangaroo-shortcut-exists)
* [Repository map](Repository-Map.md#duplicated-trees)
