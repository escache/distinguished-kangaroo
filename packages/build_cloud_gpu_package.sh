#!/usr/bin/env bash
# Build a self-contained cloud GPU solver package in packages/cloud-gpu-solver/.
set -euo pipefail

REPO="${REPO:-$(cd "$(dirname "$0")/.." && pwd)}"
PKG="$REPO/packages/cloud-gpu-solver"

echo "Building cloud GPU solver package at $PKG ..."
rm -rf "$PKG"
mkdir -p "$PKG/vultr" "$PKG/scripts" "$PKG/kangaroo_solver" "$PKG/data"

cp "$REPO/vultr/one_shot_gpu.sh" "$PKG/one_shot_gpu.sh"
cp "$REPO/vultr/requirements-gpu.txt" "$PKG/requirements-gpu.txt"
cp "$REPO/vultr/rckangaroo_cmd.py" "$PKG/vultr/rckangaroo_cmd.py"
cp "$REPO/vultr/verify_solution.py" "$PKG/vultr/verify_solution.py"
cp "$REPO/vultr/gpu_solve.py" "$PKG/vultr/gpu_solve.py"

# Convenience launcher at package root
cat > "$PKG/gpu_solve" <<'EOF'
#!/usr/bin/env bash
exec python3 "$(dirname "$0")/vultr/gpu_solve.py" "$@"
EOF
chmod +x "$PKG/gpu_solve"
cp "$REPO/scripts/setup_psckangaroo_local.sh" "$PKG/scripts/setup_psckangaroo_local.sh"
cp "$REPO/scripts/setup_rckangaroo_local.sh" "$PKG/scripts/setup_rckangaroo_local.sh"
cp "$REPO/scripts/recover_k135_from_d1.py" "$PKG/scripts/recover_k135_from_d1.py"

# Copy the kangaroo_solver package and puzzle database so the Python helpers work
# even without the full repo.
cp -r "$REPO/kangaroo_solver/"* "$PKG/kangaroo_solver/"
cp "$REPO/data/puzzle_targets.csv" "$PKG/data/puzzle_targets.csv"

# Strip unwanted artifacts
find "$PKG" -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
find "$PKG" -type f -name '*.pyc' -delete 2>/dev/null || true

# Write a short README
cat > "$PKG/README.md" <<'EOF'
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
EOF

TARBALL="$REPO/packages/cloud-gpu-solver.tar.gz"
rm -f "$TARBALL"
(cd "$REPO/packages" && tar -czf "$(basename "$TARBALL")" "$(basename "$PKG")")
echo "Package built at $PKG"
echo "Tarball: $TARBALL"
