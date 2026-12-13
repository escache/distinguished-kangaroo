# distinguished-kangaroo

**Status (August 2026):** Puzzle **#135** is **solved** (key in `data/puzzle_targets.csv`; R2=32,207, gap5 calibrated). Active hunt target is **#140** (14 BTC, pubkey exposed). Puzzles **#71** and Block 1 **w** remain **unsolved** ([btcpuzzle.info](https://btcpuzzle.info)). The headline C-Theory speedup was **retracted**; see [`output/PUZZLE_STATUS_NOTE.md`](output/PUZZLE_STATUS_NOTE.md). Tier I cubic identity holds on the 83-key corpus; focus-tier D1 hunts are the operational path for #140.

| Resource | Link |
|----------|------|
| **Knowledge base (start here)** | [`wiki/Home.md`](wiki/Home.md) — every workstream, plus the 14 unmerged branches |
| **C-Theory architecture** | [`docs/ctheory-diagram.md`](docs/ctheory-diagram.md) — tower, hunt pipeline, remainder analysis |
| **C-Theory complete map** | [`docs/ctheory-complete-architecture.md`](docs/ctheory-complete-architecture.md) — full step-by-step workflow (L0–L8, gates, runbook) |
| **Full technical report** | [`papers/bitcoin_research_manuscript.md`](papers/bitcoin_research_manuscript.md) |
| **Cheat sheet** | [`papers/CTHEORY_CHEATSHEET.md`](papers/CTHEORY_CHEATSHEET.md) |
| **GPU deployment** | [`vultr/GPU_PLAYBOOK.md`](vultr/GPU_PLAYBOOK.md) |
| **Feasibility calculator** | `python3 scripts/feasibility_report.py` — honest ETAs/costs per target |
| **Honest per-target status** | [`output/PUZZLE_STATUS_NOTE.md`](output/PUZZLE_STATUS_NOTE.md) — supersedes older cost claims |
| **Contributing** | [`CONTRIBUTING.md`](CONTRIBUTING.md) |
| **Backtest snapshot** | [`papers/snapshots/ctheory_backtest.md`](papers/snapshots/ctheory_backtest.md) · [`output/ctheory_backtest.md`](output/ctheory_backtest.md) |
| **C-Theory arithmetic** | [`papers/ctheory_arithmetic.tex`](papers/ctheory_arithmetic.tex) · [`snapshot`](papers/snapshots/ctheory_arithmetic.md) via `python3 scripts/verify_ctheory_theorems.py` |
| **Figures** | [`papers/figures/`](papers/figures/) via `python3 scripts/plot_ctheory_figures.py` |
| **BIP32 / chain-code / GLV diagram** | [`papers/bip32_mask_chaincode_glv.md`](papers/bip32_mask_chaincode_glv.md) · [`fig SVG`](papers/figures/fig_bip32_mask_chaincode_glv.svg) |

This repository contains two major workstreams:

1. **Distinguished Kangaroo / Bitcoin puzzle pipeline** — Pollard kangaroo, C-Theory hierarchy, puzzle #140 GPU hunt
2. **agentflow** — governance-first agentic framework (canonical copy: [github.com/escache/agentflow](https://github.com/escache/agentflow))

---

## Distinguished Kangaroo Solve Pipeline

Proper Pollard's kangaroo workflow for the Bitcoin puzzle distinguished points.

### What this does

1. **Parse** the binary distinguished-point dump (x-coordinates + distance metadata)
2. **Cross-reference** against all 160 puzzle addresses (sanity check)
3. **Classify** each DP as tame or wild relative to a puzzle target
4. **Detect collisions** (same x, opposite herds) and recover `d = k1 + tame_dist - wild_dist`
5. **Export** JeanLucPons/Kangaroo configs for GPU search when no collision exists yet

### Quick start — puzzle #140

```bash
# Parse binary input
python solve.py parse data/original_binary_input.txt

# Export classical kangaroo config (not recommended — use C-Theory focus tier)
python solve.py export-kangaroo --puzzle 140 -o output/puzzle140_kangaroo.txt

# C-Theory pipeline (hierarchy + strategic Δ2 + GPU D1 export)
python3 scripts/setup_puzzle140.py
python3 export_ctheory_gpu_d1.py --tier anchor
PUZZLE=140 NUM_GPUS=50 bash vultr/run_puzzle140_hunt.sh

# Contract-driven unified hunt (GPU PSC/RC; modular Σ→HuntSlot→BEC stack)
python3 scripts/compose_gpu_hunt_stack.py --tier narrow --d1-preset two_phase_high_n
python3 -m agentflow runbook examples/ctheory_unified_hunt_runbook.json --goal "p135 gpu unified"

# Analysis / confidence
python3 backtest_ctheory.py
python3 diagnose_ctheory135.py
python3 validate_ctheory_confidence.py
```

See `output/puzzle135_playbook.md` and `vultr/GPU_PLAYBOOK.md` for GPU deployment.

**Docs:** [`papers/bitcoin_research_manuscript.md`](papers/bitcoin_research_manuscript.md) (full report) · [`papers/CTHEORY_CHEATSHEET.md`](papers/CTHEORY_CHEATSHEET.md) · [`CONTRIBUTING.md`](CONTRIBUTING.md)

**Figures:** `python3 scripts/plot_ctheory_figures.py` → `papers/figures/`

### C-Theory layout

| Path | Purpose |
|------|---------|
| `kangaroo_solver/ctheory.py` | 5-level cubic hierarchy (R1→R2→S3→S4→S5) |
| `kangaroo_solver/ctheory_arithmetic.py` | Exact integer roots, digit bounds, anchor criterion, slot budget |
| `kangaroo_solver/phase2.py` | Strategic Δ2 feasibility |
| `kangaroo_solver/research.py` | Hunt priorities, TRAILING hints |
| `kangaroo_solver/wrapped_export.py` | Slot builder (Phase 2 → Phase 3) |
| `research/ctheory/hunt_ctheory_puzzle135.py` | Local hunt (CPU enumerates hints) |
| `research/ctheory/solve_puzzle135.py` | Checkpointed solver |
| `research/ctheory/export_ctheory_gpu_d1.py` | GPU D1 kangaroo export (~2^46 ops/slot) |
| `vultr/` | RCKangaroo deployment scripts |

### Research script layout

Loose research CLIs live under `research/` by topic. Root-level names like
`hunt_ctheory_puzzle135.py` are thin launchers that forward to the real files
(so existing playbooks and `vultr/` scripts keep working).

| Path | Purpose |
|------|---------|
| `research/ctheory/` | C-Theory analysis, export, hunt, validation |
| `research/puzzles/` | Per-puzzle hunt utilities (#71, #135, block 1) |
| `research/chain/` | On-chain tracing and relationship mapping |
| `research/harvest/` | Early coinbase signature harvesting |
| `research/scans/` | Address / UTXO / recoverability scanners |
| `research/analysis/` | ECDLP reduction, range checks, decompositions |
| `research/frameworks/` | Unified keyspace reference implementation |
| `benchmarks/benchmark_cpu_ec.py` | EC backend micro-benchmark |
| `osint/` | Static OSINT workflow dashboard + NeverCast loader notes |

### Block 1 coinbase puzzle (Aranyn)

```bash
python solve.py block1 data/original_binary_input.txt
python solve.py export-kangaroo --block1 -o output/block1_kangaroo.txt
```

See `output/block1_puzzle.md` for constants.

### Kangaroo-eligible puzzles (pubkey known, unsolved)

| Puzzle | BTC | Notes |
|--------|-----|-------|
| #135 | 13.5 | C-Theory focus target |
| #140–#160 | 14–16 | Classical kangaroo |

---

## agentflow

> **Canonical repository:** [github.com/escache/agentflow](https://github.com/escache/agentflow)  
> The `agentflow/` package in this repo is kept for reference; clone **agentflow** for active development.

**New here?** → [`docs/NEW_USER.md`](docs/NEW_USER.md) · run `python3 -m agentflow welcome`

**Technical reference?** → `mkdocs serve` or [`docs/TECHNICAL_GUIDE.md`](docs/TECHNICAL_GUIDE.md)

### Quick start

```bash
make setup
make dashboard      # live dashboard on port 8000
```

```bash
pip install -e ".[dev]"
python3 -m agentflow welcome
python -m agentflow setup
python -m agentflow dashboard --serve
```

### CLI

```bash
python -m agentflow parse specs/life_framework.txt -o spec.toml
python -m agentflow harness specs/life_framework.txt --flow flow_158 --trace
python -m agentflow runbook --name production --goal "SEV1 payment-api"
```

See [`docs/CLI.md`](docs/CLI.md) for the full command book.

### Model endpoint (OpenAI-compatible)

`agentflow.llm` talks to any OpenAI-compatible chat endpoint; the default target is the
Hugging Face Inference Endpoint serving the `huihui-agents-a1-abliterated-wcl` deployment
of `huihui-ai/Huihui-Agents-A1-abliterated`.

```bash
export AGENTFLOW_LLM_API_KEY=hf_...   # or HF_TOKEN
python -m agentflow llm --list-models
python -m agentflow llm --check "Summarise C-Theory in one sentence"
python -m agentflow llm - --system "You are a cryptography expert." < prompt.txt
python -m agentflow agent specs/life_framework.txt --goal "deploy safely" --planner llm
```

| Variable | Default |
|----------|---------|
| `AGENTFLOW_LLM_BASE_URL` | `https://khty6mbudeanpyim.us-east-2.aws.endpoints.huggingface.cloud` |
| `AGENTFLOW_LLM_MODEL` | `huihui-ai/Huihui-Agents-A1-abliterated` (a wrong name is auto-corrected from `/v1/models`) |
| `AGENTFLOW_LLM_API_KEY` | falls back to `HF_TOKEN` / `HUGGINGFACEHUB_API_TOKEN` / `OPENAI_API_KEY` |
| `AGENTFLOW_LLM_TIMEOUT` / `_TEMPERATURE` / `_MAX_RETRIES` | `600` / `0.2` / `4` |
| `AGENTFLOW_LLM_MAX_TOKENS` | `0` — no client-side output cap is sent |
| `AGENTFLOW_LLM_KEEP_REASONING` | unset — `<think>...</think>` blocks are stripped from replies |
| `AGENTFLOW_LLM_TRANSPORT` | `openai` SDK when installed; set to `stdlib` to force urllib |

In Python:

```python
from agentflow import ChatClient, LLMConfig, chat_completer
from agentflow.agent import LLMPlanner

print(ChatClient().complete("hello"))
planner = LLMPlanner(chat_completer(LLMConfig.from_env()))
```

Scale-to-zero endpoints return 503 while a replica boots; requests retry with backoff.

### Layout

| Path | Purpose |
|------|---------|
| `agentflow/` | Harness, runbooks, dashboard, admin control plane |
| `specs/` | Example architecture specs |
| `examples/` | Runbook JSON examples |
| `tests/` | Test suite |

---

## Install

```bash
pip install -r requirements.txt
pip install -e ".[dev]"   # agentflow dev deps
```

Python 3.10+.

### NSVs (modular primitives + compounds)

```bash
python3 -m agentflow nsv list examples/nsv_definitions.toml
python3 -m agentflow nsv derive specs/life_framework.txt -o specs/life_framework_nsv.toml
python3 -m agentflow nsv run specs/life_framework_nsv.toml BEGIN_GATEWAY_ZERO_TRANSFER --trace
```

See `examples/nsv_definitions.toml`, `specs/life_framework_nsv.toml`, and `examples/run_nsv.py`.

---

## Unified keyspace framework

Reference implementation in `research/frameworks/unified_keyspace_framework_algorithm.py` — deterministic exploration of cryptographic keyspaces with state tuple `S_i = (H_i, B_i, X_i, M_i)`, transformation registry, schedulers, measurement layers, and quantum-chaos diagnostics.

```bash
python3 unified_keyspace_framework_algorithm.py   # root launcher
```

---

## OSINT-US workflow dashboard

Static workflow-driven OSINT dashboard (`osint/index.html` + `assets/`). Type a target once and get pre-filled deep links across investigation stages.

```bash
python3 -m http.server 8080
# visit http://localhost:8080/osint/
```

---

## Research Console

Launch the local web console with `.venv/bin/python console/server.py --port 8100`
(or `python3 console/server.py`), then open http://localhost:8100. Pick one of
26 whitelisted tools from the sidebar (Kangaroo pipeline, C-Theory, Decompose,
Milk Sad, PWSK, or Shor sim), fill in its form, and click **Run** to see live
stdout and the exact argv. The **Artifacts** tab browses and renders files under
`output/`. This is a local trusted-machine tool that runs whitelisted commands
as argv only (never through a shell).

---

## Corgi Cafe chat

Real-time chat for [The Corgi Cafe](https://thecorgi.cafe) — Node.js + Socket.io server (`server/`) and React/Vite client (`client/`).

| URL hash | Room |
|----------|------|
| `#host` | Host Lounge |
| `#cafe` | Cafe Floor |
| `#builders` | Builder Desk |

```bash
cp .env.example .env
npm install
npm run dev        # API :3001, UI :5173
```

Open [http://localhost:5173/#host](http://localhost:5173/#host). OAuth (Google/X) is optional — guest mode works without credentials. See `.env.example` for callback URLs.

---

## shor-sim

Autonomous self-improving classical simulation of Shor's algorithm with BSGS/Brent/kangaroo period finding, quantum resource estimates, optional Rust acceleration (`rust/shor_fast/`), JSONL logging, and trajectory plots.

```bash
python3 -m shor_sim.cli run --initial-bits 10 --max-bits 28 --max-gens 20 --seed 0
python3 -m shor_sim.cli run --initial-bits 10 --max-bits 14 --max-gens 5 --seed 0 \
  --order-method brent --parallel \
  --jsonl output/shor_simulation_log.jsonl \
  --plot output/shor_simulation_trajectories.png
python3 -m shor_sim.cli quantum 2048
python3 -m shor_sim.cli bench --bits 24 --samples 5
python3 benchmarks/benchmark.py
```

See `papers/` for the accompanying LaTeX technical report.
