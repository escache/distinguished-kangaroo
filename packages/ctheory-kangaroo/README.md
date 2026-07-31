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
