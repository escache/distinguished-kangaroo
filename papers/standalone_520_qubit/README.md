# Classical Order Finding at the Edge of the Shor Simulation Regime

This folder is the standalone release of Cory L. Thorbeck's research report.
Its primary contribution is the classical order-finding benchmark and adaptive
experiment framework. The 520-qubit result is this work's transparent,
register-only sensitivity parameter:

\[
Q_{\mathrm{reg}} = 2b + \lceil\log_2 b\rceil = 520 \quad (b=256).
\]

It is a parameterised sensitivity baseline, not a claim to have produced a
complete optimised ECDLP circuit. Published results by Babbush et al.,
Chevignard et al., and Luo et al. are comparison anchors only.

## Contents

- `main.pdf` — compiled paper
- `main.tex`, `references.bib` — LaTeX source and bibliography
- `shor_sim/` — executable classical simulator and quantum resource model
- `benchmarks/benchmark.py` — reproducible order-finding benchmark
- `checks/` — exhaustive validation script, raw benchmark outputs, and environment record
- `tests/` — focused quantum-model tests
- `AUDIT.md` — numerical, provenance, and scope audit
- `SHA256SUMS` — bundle checksums

## Reproduce

From this folder, with Python 3.11+ and a LaTeX distribution installed:

```bash
python3 run_quantum.py
python3 -m pytest tests -q
python3 benchmarks/benchmark.py --which order --seed 2026 --samples 5 \
  --order-bits 16 20 24 26 28 30 32 34 36 --markdown
python3 checks/exhaustive_bsgs_validation.py
xelatex main.tex
bibtex main
xelatex main.tex
xelatex main.tex
```

The benchmark timings are machine-dependent. The resource-model values are
closed-form outputs and are checked exactly by the focused tests.
