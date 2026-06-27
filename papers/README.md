# Research Paper

Academic paper accompanying the `shor_sim` package.

## Build

Requires a LaTeX distribution with `pdflatex` and `bibtex`:

```bash
cd papers
pdflatex main.tex
bibtex main
pdflatex main.tex
pdflatex main.tex
```

Or:

```bash
make -C papers
```

Output: `papers/main.pdf`

## Contents

- **Section 1–2:** Introduction, preliminaries (Shor's algorithm, order finding)
- **Section 3:** Three-subprocess methodology, BSGS optimisations, algorithms
- **Section 4:** Quantum resource and wall-clock time model
- **Section 5:** Experimental evaluation (benchmarks, loop dynamics, parallel scaling)
- **Section 6:** Comparison with Gidney (2021, 2025) and Google (March 2026)
- **Section 7–8:** Discussion and conclusion
- **Appendices:** Reproducibility commands, full generation log, quantum tables

## Data sources

All tables are reproducible via:

```bash
python benchmarks/benchmark.py --seed 2026
python -m shor_sim.cli quantum 256
python -m shor_sim.cli run --initial-bits 10 --max-bits 28 --max-gens 20 --parallel --seed 2026
```
