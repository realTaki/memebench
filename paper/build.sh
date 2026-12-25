#!/usr/bin/env bash
# Rebuild the MEMEBench working-draft PDF and copy it to the site.
set -euo pipefail
cd "$(dirname "$0")"
pdflatex -interaction=nonstopmode -halt-on-error main.tex >/dev/null
bibtex main >/dev/null
pdflatex -interaction=nonstopmode -halt-on-error main.tex >/dev/null
pdflatex -interaction=nonstopmode -halt-on-error main.tex >/dev/null
cp main.pdf ../site/papers/memebench-compsac2027-draft.pdf
pdfinfo main.pdf | grep -E 'Pages|Page size'
