# Repository map

Top-level layout of `main`. File counts are approximate and exclude `__pycache__`.

## Crypto research

| Path | Contents |
| --- | --- |
| `kangaroo_solver/` | The core library: Pollard kangaroo, C-Theory decomposition, distinguished-point parsing, GPU cost model, export builders. See [Kangaroo and C-Theory](Kangaroo-and-C-Theory.md). |
| `research/` | Loose research CLIs grouped by topic: `ctheory/`, `puzzles/`, `chain/`, `harvest/`, `scans/`, `analysis/`, `frameworks/`. |
| `solve.py`, `decompose.py`, `run_ctheory.py`, `puzzle_research.py` | The four real root-level CLIs. |
| `weak_entropy_*.py`, `scan_weak_entropy_*.py`, `derive_milksad_addresses.py` | Weak-PRNG key recovery. See [Weak-entropy research](Weak-Entropy-Research.md). |
| `cuda/` | CUDA scanners (`weak_entropy_cuda.cu`, keystream headers, GPU secp256k1) plus Python validators that diff GPU keystreams against the Python models. |
| `rust/` | Cargo workspace: `shor_fast` (native BSGS), `kangaroo_fast` (batched secp256k1 stepping via PyO3), `profanity_scan` (weak-seed scanner + `.cu` kernels). |
| `vultr/`, `runpod/` | GPU provisioning, solver builds, batch runners, playbooks. See [GPU deployment](GPU-Deployment.md). |
| `packages/cloud-gpu-solver/` | Self-contained bundle (vendored `kangaroo_solver` + runner scripts) for dropping onto a rented GPU box. Rebuilt by `packages/build_cloud_gpu_package.sh`. |
| `solver_data/`, `data/` | `puzzle_targets.csv` (160 rows, 82 with keys) and `original_binary_input.txt` (the distinguished-point dump). |
| `output/` | 300+ committed reports, manifests, backtests and scan logs. Treated as evidence, not build output. |
| `papers/` | The manuscript (`bitcoin_research_manuscript.md`), the C-Theory cheat sheet, a LaTeX paper series, figures, and frozen backtest snapshots. |
| `benchmarks/` | `benchmark.py` (Shor order-finding and loop timing) and `benchmark_cpu_ec.py` (EC backend micro-benchmark). |

## Frameworks and apps

| Path | Contents |
| --- | --- |
| `agentflow/` | The harness framework: `.af` language stack, harness runtime, policy engine, SQLite audit ledger, dashboard, admin control plane. Reference copy — canonical repo is [escache/agentflow](https://github.com/escache/agentflow). See [AgentFlow](AgentFlow.md). |
| `life/` | Curated `.af` programs, `.map` files and graph specs derived from `specs/life_framework.txt`. |
| `specs/`, `examples/` | Example architecture specs, `.af` programs, runbook JSON, NSV definitions, the default policy. |
| `shor_sim/` | Self-improving classical Shor simulation, quantum resource model, puzzle circuit and manifest builders. See [Shor simulation](Shor-Simulation.md). |
| `server/`, `client/`, `package.json` | The Corgi Cafe chat app — Express + Socket.io + `better-sqlite3` backend and a React 19 / Vite client. See [Corgi Cafe chat](Corgi-Cafe-Chat.md). |
| `osint/`, `assets/` | Static OSINT workflow dashboard and its JS/CSS assets. See [OSINT dashboard](OSINT-Dashboard.md). |
| `clawbot8.py` | Standalone interactive OpenRouter agent with a shell/file tool loop. Independent of AgentFlow; needs `openai`. |

## Support

| Path | Contents |
| --- | --- |
| `tests/` | One pytest suite for everything — roughly 35 modules for AgentFlow, the rest crypto and `shor_sim`. See [Testing and CI](Testing-and-CI.md). |
| `scripts/` | Launcher generation, figure plotting, C-Theory math validation, solver setup, key-recovery helpers, AgentFlow publish scripts, the two-user chat test. |
| `docs/` | MkDocs sources. Almost entirely AgentFlow; `WEAK_ENTROPY_METHODS.md` is the exception. |
| `wiki/` | This knowledge base. |
| `.github/workflows/` | Two workflows: `docs.yml` builds the MkDocs site, `sync-to-agentflow.yml` force-pushes `main` to the AgentFlow repo. |
| `mkdocs.yml`, `agentflow.toml`, `Makefile`, `pyproject.toml` | Configuration. Note `mkdocs.yml` points at the *AgentFlow* repo, not this one. |

## The launcher pattern

46 root-level scripts are generated shims. For example `hunt_ctheory_puzzle135.py`
contains only:

```python
"""Launcher — implementation lives in `research/ctheory/hunt_ctheory_puzzle135.py`."""
_TARGET = Path(__file__).resolve().parent / "research/ctheory/hunt_ctheory_puzzle135.py"
runpy.run_path(str(_TARGET), run_name="__main__")
```

They exist so the playbooks in `vultr/` and `output/` keep working after the
research scripts were reorganised into `research/`. The mapping lives in
`scripts/gen_research_launchers.py`; regenerate with
`python3 scripts/gen_research_launchers.py`.

## Duplicated trees

Three copies of `kangaroo_solver` exist and drift independently:

| Copy | Purpose |
| --- | --- |
| `kangaroo_solver/` | The live library. |
| `packages/cloud-gpu-solver/kangaroo_solver/` | Vendored snapshot for GPU boxes, rebuilt by script. |
| `packages/ctheory-kangaroo/kangaroo_solver/` | Modular hunt stack (merged via [PR #79](https://github.com/escache/distinguished-kangaroo/pull/79)); mirrors `kangaroo_solver/` for packaging. |
