.PHONY: all clean ctheory

MAIN = main
CTHEORY = ctheory_main
LATEX = pdflatex
BIBTEX = bibtex

all: $(MAIN).pdf

ctheory: $(CTHEORY).pdf

$(MAIN).pdf: $(MAIN).tex references.bib
	$(LATEX) $(MAIN)
	$(BIBTEX) $(MAIN)
	$(LATEX) $(MAIN)
	$(LATEX) $(MAIN)

$(CTHEORY).pdf: $(CTHEORY).tex references.bib
	$(LATEX) $(CTHEORY)
	$(BIBTEX) $(CTHEORY)
	$(LATEX) $(CTHEORY)
	$(LATEX) $(CTHEORY)

clean:
	rm -f $(MAIN).pdf $(MAIN).aux $(MAIN).bbl $(MAIN).blg $(MAIN).log $(MAIN).out
	rm -f $(CTHEORY).pdf $(CTHEORY).aux $(CTHEORY).bbl $(CTHEORY).blg $(CTHEORY).log $(CTHEORY).out
