# Getting started

## Requirements

* **Python 3.11+** (`pyproject.toml` sets `requires-python = ">=3.11"`). On many
  boxes here there is no `python` on `PATH` — use `python3`.
* **Node 18+**, only for the [Corgi Cafe chat](Corgi-Cafe-Chat.md) app.
* **CUDA toolkit / `nvcc`**, only for the GPU scanners. Everything else runs on CPU.
* **Rust + maturin**, only for the optional native accelerators in `rust/`.

## Install

```bash
pip install -e ".[dev]"        # editable install + pytest
```

That pulls the crypto research dependencies declared in `pyproject.toml`:
`coincurve`, `numpy`, `scipy`, `sympy`. The `agentflow/` package itself is
stdlib-only at runtime — the dependencies belong to the kangaroo and Shor
workstreams.

Optional extras:

```bash
pip install -e ".[docs]"      # mkdocs + material + mkdocstrings (AgentFlow docs)
pip install -e ".[graph]"     # pyyaml, for AgentFlow's executable graph specs
pip install matplotlib         # figures and shor_sim trajectory plots
pip install -r clawbot-requirements.txt   # only for clawbot8.py (needs `openai`)
```

The console scripts (`agentflow`, `shor-sim`) install into `~/.local/bin`, which
is frequently not on `PATH`. Prefer the module form:

```bash
python3 -m agentflow ...
python3 -m shor_sim.cli ...
```

## Verify the install

```bash
python3 -m pytest -q --ignore=tests/test_clawbot8.py
```

Expect **470 passed, 3 skipped**. The `--ignore` is required unless you have
`openai` installed — see [Testing and CI](Testing-and-CI.md) for why.

## One command per workstream

```bash
# Kangaroo / C-Theory: show the decomposition frontier for puzzle #135
python3 decompose.py tier 135

# Kangaroo: export a GPU solver config for puzzle #135
python3 solve.py export-kangaroo --puzzle 135 -o output/puzzle135_kangaroo.txt

# Weak entropy: list the modelled PRNG families
python3 scan_weak_entropy_families.py --list

# shor_sim: quantum resource estimate for a 256-bit factoring circuit
python3 -m shor_sim.cli quantum 256

# AgentFlow: seed the store, then serve the run dashboard on :8000
python3 -m agentflow setup
python3 -m agentflow dashboard --serve --port 8000

# Corgi Cafe chat: API on :3001, UI on :5173
cp .env.example .env && npm install && npm run dev

# OSINT dashboard: static, no build step
python3 -m http.server 8080   # then open http://localhost:8080/osint/
```

## Repository conventions worth knowing before you edit

**Root scripts are usually launchers.** 46 root-level `*.py` files are generated
shims that `runpy` the real implementation under `research/` or `benchmarks/`.
Their docstring says `Launcher — implementation lives in ...`. Edit the target,
not the launcher, and regenerate with:

```bash
python3 scripts/gen_research_launchers.py
```

Genuine root implementations include `solve.py`, `decompose.py`, `run_ctheory.py`,
`puzzle_research.py`, the `weak_entropy_*.py` family, and the `backtest_*.py`
files that are not in the launcher list.

**"Lint" means the spec linter.** There is no ruff/flake8/black configuration.
`python3 -m agentflow lint <spec>` reports cycles, orphans and undefined refs in
an AgentFlow spec — it does not check Python style.

**`data/` is gitignored but two files are tracked.** `data/puzzle_targets.csv`
(160 puzzles, 82 with known keys) and `data/original_binary_input.txt` were
force-added; `solver_data/` holds the same pair as the working copy. Anything
else you drop in `data/` will be ignored.

**`output/` is a results directory, not a build directory.** Reports, manifests
and scan logs are committed there deliberately; some subdirectories
(`output/ctheory_gpu_d1/`, `output/ctheory_wrapped/`, `*.log`) are ignored.

## Where to go next

* [Repository map](Repository-Map.md) — what every top-level directory holds
* [Glossary](Glossary.md) — distinguished points, tame/wild herds, C-Theory tiers
* [Evidence and claims](Evidence-and-Claims.md) — what is proven versus retracted
