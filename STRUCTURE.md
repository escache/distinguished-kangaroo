# distinguished-kangaroo — Repository Structure (Reorganized)

> **Last reorganized:** 2026-07-31
> **Changes:** See bottom of file for change log.

## Overview

```
distinguished-kangaroo-main/
├── AGENTS.md                   # Agent definitions
├── CONTRIBUTING.md             # Contribution guide
├── MIGRATED.md                 # Migration notes (AgentFlow → external repo)
├── Makefile                    # Build targets
├── README.md                   # Project overview
├── STRUCTURE.md                # ← You are here
│
├── kangaroo_solver/            # Core C-Theory / Pollard kangaroo solver library
│   ├── ctheory_stack/          #   C-Theory stack (hunt slot, tier surface, BEC cert...)
│   ├── executors/              #   GPU/CPU executor backends
│   └── runtime/                #   Runtime module system (CUDA, Rust)
│
├── research/                   # Research implementations (organized by topic)
│   ├── analysis/               #   ECDLP reduction, range checks, BIP32 GLV, decompositions
│   ├── chain/                  #   On-chain tracing, relationship mapping, seed cracking
│   ├── ctheory/                #   C-Theory analysis, export, hunt, validation, prediction
│   ├── frameworks/             #   Unified keyspace framework algorithm
│   ├── harvest/                #   Early coinbase signature harvesting
│   ├── puzzles/                #   Per-puzzle hunt utilities (#71, #135, block 1)
│   ├── scans/                  #   Address / UTXO / recoverability / web scanners
│   └── sparse_key/             #   Sparse key analysis (peel tree, delta hunt, XOR tail, etc.)
│
├── bin/                        # CLI launcher scripts (forward to research/ implementations)
│   ├── analyze/                #   Analysis tools (ec decompose, leading zeros, bip32 glv, etc.)
│   ├── chain/                  #   Chain tracing (fanout, continue traces, relations, seed crack)
│   ├── ctheory/                #   C-Theory pipeline (decompose, hunt, export, validate, predict)
│   ├── harvest/                #   Coinbase signature harvesters
│   ├── hunt/                   #   Puzzle hunt launchers (#71, #135, block1, signer, synthesis, try keys)
│   ├── scan/                   #   Blockchain/web scanners (address, UTXO, signatures, bitsavers)
│   └── sparse_key/             #   Sparse key analysis launchers (backtest, bloom, delta hunt, etc.)
│
├── tools/                      # Standalone tool scripts (implementation lives here)
│   ├── analysis/               #   Analytical scripts (creator oracle, lattice, set bits)
│   ├── backtest/               #   Backtesting scripts (slots, decomposition, pipeline)
│   ├── hunt/                   #   Hunt scripts (bit flip, shift windows, multi-significant)
│   ├── pipeline/               #   Pipeline scripts (decompose, export, run ctheory)
│   ├── scan/                   #   Scan scripts (puzzle reflections, weak entropy, Loyce)
│   ├── simulation/             #   Educational demos (ECDLP, PWSK)
│   ├── utils/                  #   Utilities (solve, clawbot8)
│   └── weak_entropy/           #   Weak entropy research (milksad, PRNG families, wallet)
│
├── benchmarks/                 # Performance benchmarks
│   ├── benchmark_shor_sim.py   #   Shor's algorithm simulation timing
│   └── benchmark_cpu_ec.py     #   EC backend benchmarks (launcher in bin/analyze/)
│
├── ctheory_sim/                # C-Theory simulation package
├── shor_sim/                   # Shor's algorithm simulation package
├── console/                    # Local web research console
├── server/                     # Corgi Cafe chat server (Node.js + Socket.io)
├── client/                     # Corgi Cafe chat client (React + Vite)
│
├── cuda/                       # CUDA GPU kernels
│   ├── ctheory_modules/        #   C-Theory CUDA modules (d1_search, herd_step, pwsk_budget)
│   └── vanity/                 #   Vanity address CUDA miners
├── rust/                       # Rust acceleration crates
│   ├── kangaroo_fast/          #   Fast kangaroo implementation
│   ├── profanity_chain/        #   Profanity chain scanner
│   ├── profanity_scan/         #   Profanity address scanner
│   └── shor_fast/              #   Fast Shor simulation
│
├── data/                       # Input data (binary DP dump, puzzle targets)
├── output/                     # Output artifacts (organized by type)
│   ├── json/                   #   JSON reports & structured data
│   ├── md/                     #   Markdown analysis reports
│   ├── txt/                    #   Plain text outputs
│   ├── log/                    #   Execution logs
│   ├── csv/                    #   CSV data exports
│   ├── html/                   #   HTML reports
│   ├── pdf/                    #   PDF reports
│   ├── phase3/                 #   Phase 3 GPU configs
│   ├── forward_reduction/      #   Forward reduction window outputs
│   │   └── reduction_windows/  #     Per-window reduction artifacts
│   └── shor_sim/               #   Shor simulation manifests
│       └── manifests/          #     Per-puzzle manifest files
│
├── docs/                       # Documentation (mkdocs)
│   ├── puzzle140/              #   Puzzle #140 documentation
│   └── stylesheets/            #   Custom CSS
├── wiki/                       # GitHub wiki content (knowledge base)
├── papers/                     # LaTeX research papers & figures
│   ├── figures/                #   Paper figures (PNG, SVG)
│   ├── generated/              #   Auto-generated evidence TeX
│   ├── series/                 #   Paper series (paper01–paper27, cheatsheets, prompts)
│   ├── snapshots/              #   Backtest snapshots
│   └── includes/               #   LaTeX includes
│
├── assets/                     # Web assets (CSS, JS, BIP39 wordlist)
├── examples/                   # AgentFlow examples (.af, runbooks, policies)
├── life/                       # Life framework (agentic system specs)
│   ├── components/             #   Life component definitions
│   ├── composites/             #   Life composite flows
│   ├── map/                    #   Life map definitions
│   ├── operational/            #   Operational specs
│   └── spec/                   #   Spec definitions
├── specs/                      # Architecture specifications
├── scripts/                    # Build & utility scripts
├── tests/                      # Test suite (pytest)
│   └── fixtures/               #   Test fixtures
│
├── packages/                   # Distribution build packages (self-contained)
│   ├── cloud-gpu-solver/       #   Self-contained GPU solver package
│   └── ctheory-kangaroo/       #   C-Theory kangaroo distribution package
├── vultr/                      # Vultr GPU deployment scripts & configs
├── runpod/                     # RunPod deployment scripts
├── osint/                      # OSINT workflow dashboard (static HTML)
│
├── .cursor/                    # Cursor IDE agent definitions
├── .github/                    # GitHub Actions workflows
│
├── pyproject.toml              # Python project config
├── requirements.txt            # Python dependencies
├── package.json                # Node.js (Corgi Cafe chat)
├── package-lock.json
├── mkdocs.yml                  # MkDocs config
├── .env.example                # Environment template
├── .gitignore
│
└── *.py -> bin/*/ or tools/*/  # Backward-compatible symlinks
```

## Semantic Categories

### Core Library (`kangaroo_solver/`)
The main solver library implementing C-Theory hierarchy, Pollard kangaroo, and GPU pipeline. Contains the core algorithm modules (ctheory.py, ctheory_arithmetic.py, kangaroo.py, etc.), the C-Theory stack (hunt slot, tier surface, BEC cert), executor backends, and runtime module system (CUDA, Rust).

### Research (`research/`)
Topic-organized research implementations — each subdirectory has `__init__.py` and contains the actual logic that `bin/` launchers forward to via `runpy.run_path()`.

| Subdirectory | Contents |
|---|---|
| `analysis/` | ECDLP reduction, range checks, BIP32 GLV, spent block encoding |
| `chain/` | On-chain tracing, fanout analysis, relationship mapping, seed cracking |
| `ctheory/` | C-Theory decompose, hunt, export, validate, phase solver, prediction |
| `frameworks/` | Unified keyspace framework algorithm |
| `harvest/` | Early coinbase signature harvesting |
| `puzzles/` | Per-puzzle hunt utilities (#71, #135, block 1) |
| `scans/` | Address/UTXO/recoverability/web scanners |
| `sparse_key/` | Sparse key analysis (peel tree, delta hunt, XOR tail, generated, etc.) |

### CLI Launchers (`bin/`)
Thin Python scripts that use `runpy.run_path()` to forward execution to the real implementation in `research/`. These exist at root as symlinks for backward compatibility.

| Subdirectory | Purpose |
|---|---|
| `analyze/` | Analysis tools (ec decompose, leading zeros, bip32 glv, benchmark) |
| `chain/` | Chain tracing (fanout, continue traces, relations, seed crack) |
| `ctheory/` | C-Theory pipeline (decompose, hunt, export, validate, predict) |
| `harvest/` | Coinbase signature harvesters |
| `hunt/` | Puzzle hunt launchers (#71, #135, block1, signer, synthesis, try keys) |
| `scan/` | Blockchain/web scanners (address, UTXO, signatures, bitsavers) |
| `sparse_key/` | Sparse key analysis launchers (12 scripts) |

### Standalone Tools (`tools/`)
Full standalone scripts that don't forward to `research/` — they are the implementation itself.

| Subdirectory | Contents |
|---|---|
| `analysis/` | Creator oracle, lattice candidates, set bits, search narrowing |
| `backtest/` | All-keys slots, deeper decomposition, hunt pipeline, phase3 |
| `hunt/` | Bit flip, shift windows, multi-significant, ctheory puzzle135 |
| `pipeline/` | Decompose, export (ctheory phase2, GPU D1, relation bundle), run |
| `scan/` | Puzzle reflections, weak entropy addresses/families/repos, Loyce index |
| `simulation/` | ECDLP reproducible demo, PWSK demo |
| `utils/` | Solve utilities, clawbot8 |
| `weak_entropy/` | Milksad addresses, PRNG families, cluster, wallet |

**Note:** 3 files exist in both `tools/` and `research/` with differing content:
- `tools/backtest/backtest_hunt_pipeline.py` ↔ `research/ctheory/backtest_hunt_pipeline.py`
- `tools/hunt/hunt_ctheory_puzzle135.py` ↔ `research/ctheory/hunt_ctheory_puzzle135.py`
- `tools/pipeline/export_ctheory_gpu_d1.py` ↔ `research/ctheory/export_ctheory_gpu_d1.py`

The `research/` versions are the canonical implementations (what `bin/` launchers forward to). The `tools/` versions are standalone variants with different feature sets.

### Infrastructure
- `server/` + `client/` — Corgi Cafe chat application (Node.js + React)
- `vultr/` + `runpod/` — Cloud GPU deployment scripts and configurations
- `cuda/` + `rust/` — GPU kernels and Rust acceleration crates

### Data & Output
- `data/` — Input data (binary DP dump, puzzle targets CSV). Single canonical source.
- `output/` — All generated artifacts organized by type (json/, md/, txt/, log/, csv/, html/, pdf/)

### Documentation & Papers
- `docs/` — MkDocs technical documentation (CLI, framework, weak entropy methods, etc.)
- `wiki/` — GitHub wiki content (knowledge base with branch catalog, evidence, glossary)
- `papers/` — LaTeX research papers and figures (organized by type: figures/, series/, snapshots/)

### Distribution Packages (`packages/`)
Self-contained build packages that duplicate subsets of the repo for distribution:
- `cloud-gpu-solver/` — Minimal GPU solver package (kangaroo_solver subset + vultr scripts)
- `ctheory-kangaroo/` — Full C-Theory kangaroo distribution (kangaroo_solver + cuda + rust)

These are **intentional distribution copies** — not misplaced. They are built via scripts in `packages/`.

### Removed / Cleaned Up
The following were removed during reorganization (archived to `/tmp/`):
- **`agentflow/`** — Vendored plain copy of [escache/agentflow](https://github.com/escache/agentflow) (see `MIGRATED.md`). AgentFlow has moved to its own repository.
- **`agentflow.toml`** — AgentFlow configuration file (belonged with agentflow/)
- **`solver_data.DEPRECATED/`** — Stale duplicate of `data/` (both files were identical)
- **`bin/utils/`** — Removed duplicate launchers (`synthesis_puzzle71_solver.py`, `try_all_puzzle_keys.py`) that were identical to those in `bin/hunt/`. `benchmark_cpu_ec.py` moved to `bin/analyze/`.

### Renamed
- **`research/sparse_key/sparse_key_grow.py`** → **`sparse_key_generated.py`** — Script name now matches its output files (`output/txt/sparse_key_generated.txt`, `output/json/sparse_key_generated.json`)

## Migration Notes

Scripts were reorganized from root into `bin/` and `tools/`:
- **Launchers** (thin wrappers forwarding to `research/`) → `bin/`
- **Standalone implementations** → `tools/`
- Backward-compatible symlinks remain at root

### Launcher Path Convention

All `bin/` launchers use the following pattern to resolve the target implementation:
```python
_TARGET = Path(__file__).resolve().parent.parent.parent / "research/<topic>/<script>.py"
```
This traverses up from `bin/<subdir>/` to the repo root, then into `research/<topic>/`.

## Reorganization Change Log

| Date | Change |
|---|---|
| 2026-07-31 | **Fixed ALL 50 bin/ launcher path bugs** — changed `Path(__file__).resolve().parent` → `Path(__file__).resolve().parent.parent.parent` to correctly resolve research/ implementations from 3-levels-deep launcher scripts |
| 2026-07-31 | **Created 9 missing bin/ launchers** for research files that lacked CLI entry points: `analyze_bip32_glv`, `crack_time_will_tell_seed`, `multi_esplora`, `backtest_hunt_pipeline`, `export_ctheory_gpu_d1`, `hunt_ctheory_puzzle135`, `scan_old_bitcoin_sites`, `search_bitsavers_ctheory`, `search_ctheory_structure_web` |
| 2026-07-31 | **Moved misplaced launchers** — copied `synthesis_puzzle71_solver.py` and `try_all_puzzle_keys.py` from `bin/utils/` to `bin/hunt/` (their implementations live in `research/puzzles/`) |
| 2026-07-31 | **Removed empty `bin/backtest/` directory** — no launchers belonged there |
| 2026-07-31 | **Removed agentflow/ and agentflow.toml** — vendored external copy of escache/agentflow (moved to own repo) |
| 2026-07-31 | **Removed solver_data.DEPRECATED/** — stale duplicate of data/ (identical files) |
| 2026-07-31 | **Removed bin/utils/** — eliminated duplicate launchers; moved benchmark_cpu_ec.py to bin/analyze/ |
| 2026-07-31 | **Created 12 bin/sparse_key/ launchers** — added CLI entry points for all research/sparse_key/ scripts |
| 2026-07-31 | **Renamed sparse_key_grow.py → sparse_key_generated.py** — name now matches output files |
| 2026-07-31 | **Updated STRUCTURE.md** — documented all changes, added distribution packages section, cleanup log |

All existing symlinks, launcher paths, and cross-references remain intact (backward compatible).

## Latest Cleanup (2026-07-31)

| Change | Details |
|---|---|
| **Removed `STRUCTURE.md.bak`** | Orphaned backup file at root — cleaned up |
| **Added 6 missing root symlinks** | `analyze_bip32_glv.py`, `multi_esplora.py`, `crack_time_will_tell_seed.py`, `search_ctheory_structure_web.py`, `scan_old_bitcoin_sites.py`, `search_bitsavers_ctheory.py` — all had `bin/` launchers but lacked backward-compatible root symlinks |
| **Added `benchmark_shor_sim` launcher + symlink** | Created `bin/analyze/benchmark_shor_sim.py` (launcher) + root symlink, matching the pattern of `benchmark_cpu_ec.py` |
| **Renamed `research/ctheory/predict_puzzle.py`** | → `predict_ctheory_puzzle140.py` to match its `bin/ctheory/` launcher and root symlink name; updated launcher's `_TARGET` path accordingly |
