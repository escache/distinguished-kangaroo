# Research Paper

Academic papers for the `distinguished-kangaroo` repository.

## Cory L. Thorbeck Research Series (Papers 1--27)

| # | LaTeX source | Topic |
|---|--------------|-------|
| 01 | `ctheory_main.tex` | C-Theory five-level cubic hierarchy |
| 02--27 | `series/paperNN_*.tex` | See `RESEARCH_PAPER_PROMPTS.md` |

**Author:** Cory L. Thorbeck · **Date:** July 2026

### Build entire series

```bash
cd papers
make series    # paper01 + papers 02-27 → PDFs
```

### Build individual papers

```bash
cd papers
make ctheory                              # paper 01
pdflatex series/paper05_two_phase_narrowing
bibtex series/paper05_two_phase_narrowing
pdflatex series/paper05_two_phase_narrowing
pdflatex series/paper05_two_phase_narrowing
```

### Regenerate series sources (01 evidence + 02--27)

```bash
python3 papers/generate_paper_series.py   # no line limits; embeds full snapshots + manuscript
```

Papers include a **Complete Repository Evidence (Unabridged)** section with full
`snapshots/`, manuscript excerpts, source code, and JSON---nothing truncated.

## shor-sim paper (`main.tex`)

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
