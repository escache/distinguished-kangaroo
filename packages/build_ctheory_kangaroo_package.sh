#!/usr/bin/env bash
# Build packages/ctheory-kangaroo — Rust base + modules + CUDA stubs.
set -euo pipefail

REPO="${REPO:-$(cd "$(dirname "$0")/.." && pwd)}"
PKG="$REPO/packages/ctheory-kangaroo"

echo "Building ctheory-kangaroo package at $PKG ..."
rm -rf "$PKG"
mkdir -p "$PKG/kangaroo_solver" "$PKG/cuda/ctheory_modules" "$PKG/rust/kangaroo_fast" \
         "$PKG/scripts" "$PKG/data" "$PKG/examples"

# Python runtime + stack
cp -a "$REPO/kangaroo_solver/." "$PKG/kangaroo_solver/"
# CUDA module tree
cp -a "$REPO/cuda/ctheory_modules/." "$PKG/cuda/ctheory_modules/"
cp "$REPO/cuda/secp256k1_gpu.cuh" "$PKG/cuda/secp256k1_gpu.cuh"
# Rust base sources (build with maturin on target machine)
cp -a "$REPO/rust/kangaroo_fast/." "$PKG/rust/kangaroo_fast/"
cp "$REPO/rust/Cargo.toml" "$PKG/rust/Cargo.toml" 2>/dev/null || true

cp "$REPO/scripts/compose_gpu_hunt_stack.py" "$PKG/scripts/" 2>/dev/null || true
cp "$REPO/scripts/ctheory_runtime_status.py" "$PKG/scripts/"
cp "$REPO/scripts/gate_unified_hunt.py" "$PKG/scripts/" 2>/dev/null || true
cp "$REPO/scripts/allocate_pwsk_slot_budgets.py" "$PKG/scripts/" 2>/dev/null || true
cp "$REPO/examples/ctheory_unified_hunt_runbook.json" "$PKG/examples/" 2>/dev/null || true
cp "$REPO/data/puzzle_targets.csv" "$PKG/data/puzzle_targets.csv"

find "$PKG" -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
find "$PKG" -type f -name '*.pyc' -delete 2>/dev/null || true

cat > "$PKG/pyproject.toml" <<'EOF'
[build-system]
requires = ["setuptools>=68", "maturin>=1.4,<2.0"]
build-backend = "setuptools.build_meta"

[project]
name = "ctheory-kangaroo"
version = "0.1.0"
description = "C-Theory hunt stack: Rust kangaroo_fast base + modular CUDA ports"
requires-python = ">=3.10"
dependencies = []

[project.optional-dependencies]
rust = []
dev = ["pytest>=7", "maturin>=1.4"]

[tool.setuptools.packages.find]
include = ["kangaroo_solver*"]
EOF

cat > "$PKG/README.md" <<'EOF'
# ctheory-kangaroo

Owned kangaroo stack for C-Theory hunts.

## Architecture (build order)

1. **BASE** — `rust/kangaroo_fast` (~40–50× Python batched affine herd)
2. **MODULE** — ports in `kangaroo_solver/runtime/` (`herd_step`, `d1_search`, …)
3. **CUDA** — `cuda/ctheory_modules/<id>/` (stubs → kernels)
4. **PKG** — this directory

External PSC/RC is only a *bridge* until CUDA `d1_search` is ready.

## Setup (Rust base)

```bash
python3 -m pip install maturin
python3 -m maturin build --release -m rust/kangaroo_fast/Cargo.toml
python3 -m pip install rust/target/wheels/kangaroo_fast-*.whl
python3 scripts/ctheory_runtime_status.py --require-rust
```

## Status

```bash
python3 scripts/ctheory_runtime_status.py --json
```

## CUDA modules

See `cuda/ctheory_modules/README.md`. Mark ready with an empty `.ready` file
in the module dir after kernels ship.
EOF

cat > "$PKG/build_rust_base.sh" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
python3 -m pip install -q maturin
python3 -m maturin build --release -m "$ROOT/rust/kangaroo_fast/Cargo.toml"
python3 -m pip install --force-reinstall "$ROOT"/rust/target/wheels/kangaroo_fast-*.whl
python3 "$ROOT/scripts/ctheory_runtime_status.py" --require-rust
EOF
chmod +x "$PKG/build_rust_base.sh"

echo "Done. Package root: $PKG"
python3 - <<PY
from pathlib import Path
p = Path("$PKG")
print("files", sum(1 for _ in p.rglob("*") if _.is_file()))
PY
