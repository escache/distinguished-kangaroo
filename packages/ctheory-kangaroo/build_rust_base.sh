#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
python3 -m pip install -q maturin
python3 -m maturin build --release -m "$ROOT/rust/kangaroo_fast/Cargo.toml"
python3 -m pip install --force-reinstall "$ROOT"/rust/target/wheels/kangaroo_fast-*.whl
python3 "$ROOT/scripts/ctheory_runtime_status.py" --require-rust
