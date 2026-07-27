# Cloud GPU solver package

Self-contained one-shot runner for `pscamillo/PSCKangaroo` (or `RCKangaroo`) on a
fresh cloud GPU Ubuntu instance.

## Quick start

```bash
# On the GPU box, after extracting this directory:
SOLVER=psckangaroo RAMLIMIT=8 bash one_shot_gpu.sh /path/to/config.txt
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

## Rebuild from the main repo

```bash
bash packages/build_cloud_gpu_package.sh
```
