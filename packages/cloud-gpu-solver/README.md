# Cloud GPU solver package

Self-contained one-shot runner for `pscamillo/PSCKangaroo` (or `RCKangaroo`) on a
fresh cloud GPU Ubuntu instance.

## Quick start

```bash
# On the GPU box, after extracting this directory:

# One-shot runner
SOLVER=psckangaroo RAMLIMIT=8 bash one_shot_gpu.sh /path/to/config.txt

# Unified CLI
./gpu_solve run /path/to/config.txt --solver psckangaroo --ramlimit 8
./gpu_solve batch /path/to/configs_dir --solver psckangaroo --ramlimit 8
./gpu_solve list /path/to/configs_dir
./gpu_solve status
```

`config.txt` must be a 3-line kangaroo config:
```
<range_min hex>
<range_max hex>
<compressed pubkey>
```

## What it does

1. Verifies `nvidia-smi` is present.
2. Installs system packages (`git`, `build-essential`, `python3-venv`).
3. Creates a Python venv and installs runtime deps.
4. Builds PSCKangaroo (or RCKangaroo) for the detected GPU architecture.
5. Runs the solver and attempts to recover/verify any `RESULTS.TXT` hit.

## CLI subcommands

- `setup` — install deps and build solver
- `list <dir>` — show 3-line config files
- `run <config>` — run a single config
- `batch <dir>` — run all configs sequentially
- `status` — show `RESULTS.TXT` and latest log
- `recover <RESULTS.TXT>` — recover/verify a hit

## Rebuild from the main repo

```bash
bash packages/build_cloud_gpu_package.sh
```
