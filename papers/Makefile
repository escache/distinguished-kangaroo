.PHONY: all clean ctheory ctheory-arith series series-pdf help generated

MAIN = main
CTHEORY = ctheory_main
CTARITH = ctheory_arithmetic
LATEX = pdflatex
BIBTEX = bibtex

GENERATED = generated/paper01_evidence.tex

# Paper 01 = ctheory_main.tex; papers 02-27 in series/
SERIES_SRCS = $(wildcard series/paper*.tex)
SERIES_PDFS = $(SERIES_SRCS:.tex=.pdf)

all: $(MAIN).pdf

generated:
	python3 generate_paper_series.py

ctheory: $(GENERATED) $(CTHEORY).pdf

ctheory-arith: $(CTARITH).pdf

# Build all 27 Thorbeck papers (01 + series 02-27) plus the arithmetic companion
series: generated $(CTHEORY).pdf $(CTARITH).pdf $(SERIES_PDFS)
	@echo "Built paper01 ($(CTHEORY).pdf), $(CTARITH).pdf, and $(words $(SERIES_PDFS)) series papers."

series-pdf: generated $(SERIES_PDFS)

help:
	@echo "Targets:"
	@echo "  make              -> papers/main.pdf (shor-sim)"
	@echo "  make ctheory      -> papers/ctheory_main.pdf (paper 01)"
	@echo "  make ctheory-arith-> papers/ctheory_arithmetic.pdf (arithmetic companion)"
	@echo "  make series       -> paper01 + all series/paperNN_*.pdf"
	@echo "  make series-pdf   -> series papers only (02-27)"

# --- shor-sim main paper ---
$(MAIN).pdf: $(MAIN).tex references.bib
	$(LATEX) $(MAIN)
	$(BIBTEX) $(MAIN)
	$(LATEX) $(MAIN)
	$(LATEX) $(MAIN)

# --- C-Theory paper 01 ---
$(CTHEORY).pdf: $(CTHEORY).tex references.bib includes/thorbeck_preamble.tex $(GENERATED)
	$(LATEX) -interaction=nonstopmode $(CTHEORY)
	$(BIBTEX) $(CTHEORY)
	$(LATEX) -interaction=nonstopmode $(CTHEORY)
	$(LATEX) -interaction=nonstopmode $(CTHEORY)

# --- C-Theory arithmetic companion (no generated evidence input) ---
$(CTARITH).pdf: $(CTARITH).tex references.bib includes/thorbeck_preamble.tex
	$(LATEX) $(CTARITH)
	$(BIBTEX) $(CTARITH)
	$(LATEX) $(CTARITH)
	$(LATEX) $(CTARITH)

# --- Series papers 02-27 ---
series/%.pdf: series/%.tex references.bib includes/thorbeck_preamble.tex
	$(LATEX) -interaction=nonstopmode -output-directory=series series/$(notdir $*).tex
	-$(BIBTEX) series/$(notdir $*)
	$(LATEX) -interaction=nonstopmode -output-directory=series series/$(notdir $*).tex
	$(LATEX) -interaction=nonstopmode -output-directory=series series/$(notdir $*).tex

clean:
	rm -f $(MAIN).pdf $(MAIN).aux $(MAIN).bbl $(MAIN).blg $(MAIN).log $(MAIN).out
	rm -f $(CTHEORY).pdf $(CTHEORY).aux $(CTHEORY).bbl $(CTHEORY).blg $(CTHEORY).log $(CTHEORY).out
	rm -f $(CTARITH).pdf $(CTARITH).aux $(CTARITH).bbl $(CTARITH).blg $(CTARITH).log $(CTARITH).out
	rm -f series/*.pdf series/*.aux series/*.bbl series/*.blg series/*.log series/*.out
