# Rust BSGS (`shor_fast`)

Native iterative-deepening baby-step/giant-step order finding, mirroring `shor_sim.core._order_bsgs`.

## Quick test (no Python)

```bash
cd rust
cargo test -p shor_fast --release
cargo run -p shor_fast --release --bin bench
```

## Python bindings (optional)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install maturin pytest
pip install -e ".[test]"
python3 -m maturin develop --release -m rust/shor_fast/Cargo.toml
python3 -c "from shor_fast import order_bsgs; print(order_bsgs(5, 91))"
pytest -q
```

PyO3 call overhead dominates for small `u64` inputs; the native binary benchmark shows the core kernel speed. Wire into `shor_sim` as `method="rust"` only for large `n` once integrated.
