# Bitsavers mining notes

## Acquisition

- Source index: `/tmp/bs_pdf_index.txt`; the requested index was used to build `download_list.tsv`.
- Direct bulk HTTPS fetching from `bitsavers.org` was stopped immediately after the revised politeness constraint. The one accidentally completed direct file (`mit/ai/aim/AIM-554-Stallman.pdf`) was removed.
- Approved mirror used: `rsync://eldanna.ocaml.nl/bitsavers`.
- Mirror module/listing check: `rsync rsync://eldanna.ocaml.nl/bitsavers`.
- Stanford invocation (stopped after approximately 20 minutes): `rsync -a --partial --bwlimit=8000 rsync://eldanna.ocaml.nl/bitsavers/pdf/stanford/Stanford_CS_TR_Collection_2025-12-12/OCR/ /home/ubuntu/bitsavers_mining/pdfs/stanford/Stanford_CS_TR_Collection_2025-12-12/OCR/`
- Small-subtree invocations:
  - `rsync -a --partial --bwlimit=8000 rsync://eldanna.ocaml.nl/bitsavers/pdf/xerox/parc/techReports/ /home/ubuntu/bitsavers_mining/pdfs/xerox/parc/techReports/`
  - `rsync -a --partial --bwlimit=8000 rsync://eldanna.ocaml.nl/bitsavers/pdf/acm/collected_algorithms_from_acm/ /home/ubuntu/bitsavers_mining/pdfs/acm/collected_algorithms_from_acm/`
  - `rsync -a --partial --bwlimit=8000 rsync://eldanna.ocaml.nl/bitsavers/pdf/ibm/ssp/ /home/ubuntu/bitsavers_mining/pdfs/ibm/ssp/`
  - `rsync -a --partial --bwlimit=8000 rsync://eldanna.ocaml.nl/bitsavers/pdf/ibm/cambridgeScientificCenter/ /home/ubuntu/bitsavers_mining/pdfs/ibm/cambridgeScientificCenter/`
  - `rsync -a --partial --bwlimit=8000 rsync://eldanna.ocaml.nl/bitsavers/pdf/ibm/1130/subroutines/ /home/ubuntu/bitsavers_mining/pdfs/ibm/1130/subroutines/`
- `rsync` and `poppler-utils` were installed with `sudo -n apt-get update -qq && sudo -n apt-get install -y -qq rsync poppler-utils`.
- Downloaded: 606 PDFs total: Stanford OCR 445/839, Xerox PARC techReports 133, ACM collected algorithms 3, IBM SSP 3, IBM Cambridge Scientific Center 7, IBM 1130 subroutines 15.
- Stanford coverage was capped by the approximately 20-minute time limit; 394 Stanford OCR files were not covered.
- Skipped entirely: `pdf/dec/tech_reports/`, `pdf/mit/ai/aim/`, `mit/lcs/tr/`, `ibm`/other requested branches not in the priority acquisition pass, and filename-filtered `thinkingMachines/` and `cray/` entries.
- Disk after acquisition: approximately 90 GiB available; downloaded PDFs occupy approximately 8.3 GiB.

## Extraction and keyword mining

- `pdftotext -layout` was run for every PDF, with one `.txt` sidecar alongside each PDF.
- The earlier exploratory pass left a `texts/` cache directory; the authoritative sidecars and deliverable tables cover the 606 PDFs currently in `pdfs/`.
- No-text files: 22, listed in `no-text.txt`.
- Keyword totals across the 606 table rows: ECDLP_CORE 11, NUMBER_THEORY 498, BIGINT_ARITH 195, RANDOM_WALK 18, HASH_COLLISION 655, PARALLEL 488, FIT_PREDICT 2087, EXT_SORT 15; 3967 total hits.
- `shortlist.md` contains 52 documents: 5 with ECDLP_CORE hits and 47 meeting the multi-class threshold.
- Title extraction is heuristic and evidence-only: first-page text furniture is filtered, then the first plausible title/author/year lines are retained. No relevance conclusions were added.
