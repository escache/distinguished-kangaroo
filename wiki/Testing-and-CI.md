# Testing and CI

## Running the suite

```bash
python3 -m pytest -q --ignore=tests/test_clawbot8.py
```

Result on `main` at the time of writing: **470 passed, 3 skipped** in about two
minutes.

The `--ignore` is not optional unless you have installed `openai`. `clawbot8.py`
raises `SystemExit(1)` at import time when `openai` is missing, and pytest turns
that into an `INTERNALERROR` during collection that aborts the entire run:

```
INTERNALERROR>   File "/workspace/clawbot8.py", line 31, in <module>
INTERNALERROR>     raise SystemExit(1) from None
no tests ran in 0.26s
```

Either ignore the file or `pip install -r clawbot-requirements.txt`. `make test`
runs plain `pytest -q` and hits this.

`pyproject.toml` sets `testpaths = ["tests"]`, so bare `pytest` collects the same
74 modules.

## What the 74 test modules cover

One flat suite serves every workstream.

| Area | Representative modules |
| --- | --- |
| C-Theory pipeline | `test_ctheory_pipeline.py`, `test_ctheory_phase_solver.py`, `test_phase2_search.py`, `test_phase3_space_backtest.py`, `test_deeper_decomposition.py`, `test_fused_r2_ranking.py`, `test_search_narrowing.py`, `test_d1_narrowing.py`, `test_confidence.py` |
| Kangaroo core and EC | `test_core.py`, `test_kangaroo_native_hits.py`, `test_glv_scalar_mul.py`, `test_pwsk.py`, `test_reduction_export.py` |
| Export and cost | `test_gpu_cost.py`, `test_bec_export.py`, `test_decompose_cli.py` |
| Weak entropy | `test_weak_entropy_families.py`, `test_weak_entropy_derive.py`, `test_weak_entropy_cuda_port.py`, `test_profanity_scan.py`, `test_verify_scan_hits.py` |
| Alternative hunts | `test_bit_flip_hunt.py`, `test_shift_window_hunt.py`, `test_puzzle131_analysis.py`, `test_missing_cue_audit.py` |
| shor_sim | `test_loop.py`, `test_improvement.py`, `test_analysis.py`, `test_quantum.py`, `test_reporting.py`, `test_factor_fast.py`, `test_circuit.py`, `test_manifest.py` |
| AgentFlow language and runtime | `test_af.py`, `test_af_typecheck.py`, `test_af_parser_errors.py`, `test_parser.py`, `test_spec_toml.py`, `test_gates.py`, `test_harness.py`, `test_orchestrator.py`, `test_agent.py` |
| AgentFlow governance | `test_policy.py`, `test_ledger.py`, `test_auth.py`, `test_governance_v2.py`, `test_reports_webhook.py` |
| AgentFlow surfaces | `test_dashboard.py`, `test_admin.py`, `test_runbook_runner.py`, `test_runbook_remote.py`, `test_nsv.py`, `test_life_af.py`, `test_life_map.py`, `test_life_adapters.py`, `test_graph_spec.py` |
| This knowledge base | `test_wiki_knowledge_base.py` |

`tests/test_weak_entropy_cuda_port.py` is the most interesting one: it asserts the
CUDA keystreams in `cuda/weak_entropy_keystreams.cuh` are byte-identical to the
Python models in `weak_entropy_families.py`, which is what makes the GPU sweeps
trustworthy.

## Non-pytest checks

```bash
# C-Theory math validation (independent of pytest)
python3 scripts/validate_ctheory_math.py
python3 analyze_ctheory_puzzle135.py --self-test    # self-test against #130

# Backtests that double as regression evidence
python3 backtest_ctheory.py
python3 validate_ctheory_confidence.py

# AgentFlow spec linter — this is what "lint" means in this repo
python3 -m agentflow lint specs/life_framework.txt

# Corgi Cafe end-to-end socket test (needs the dev server running)
node scripts/two-user-chat-test.mjs

# CUDA keystream parity, on a machine with nvcc
python3 cuda/validate_keystreams.py --cmd "./weak_entropy_cuda --dump-keys --family {family} ..."
```

There is **no configured Python style checker**. `ruff` appears in the `docs`
extra but no ruff configuration or CI step exists, and `python3 -m agentflow lint`
analyses AgentFlow specs (cycles, orphans, undefined refs), not code style.

## What CI actually runs

Two workflows, and **neither runs the test suite**.

| Workflow | Trigger | Action |
| --- | --- | --- |
| `.github/workflows/docs.yml` | push and PR to `main` | Python 3.12, `pip install -e ".[docs]"`, `mkdocs build`, upload `site/` as artifact `agentflow-docs` |
| `.github/workflows/sync-to-agentflow.yml` | push to `main`, manual dispatch | Force-pushes `HEAD` to `escache/agentflow` using the `AGENTFLOW_SYNC_TOKEN` secret |

Consequences worth internalising:

* **Tests are a local-discipline thing.** A PR can be red and CI will still be
  green. `CONTRIBUTING.md` puts `python3 -m pytest -q` on the PR checklist for
  exactly this reason.
* **`mkdocs build` is the only gate**, and `mkdocs.yml` describes the *AgentFlow*
  site (`repo_url: github.com/escache/agentflow`). Breaking a doc reference under
  `docs/` fails CI; breaking the kangaroo solver does not.
* **Every push to `main` force-pushes this whole repository** — crypto research
  included — to `escache/agentflow`. That is by design per `MIGRATED.md`, but it
  means `main` is effectively published twice.

## PR checklist from `CONTRIBUTING.md`

- `python3 -m pytest -q` passes
- New empirical claims carry an `output/` artifact or stdout in the PR description
- GPU cost uses `kangaroo_solver/gpu_cost.py` assumptions or documents the deviation
- The manuscript appendix is updated if the hypothesis table changes
- No credentials, API keys, or `.env` files committed
