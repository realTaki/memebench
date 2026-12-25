#!/usr/bin/env bash
# Rebuild figures, compile the MEMEBench working-draft PDF, and copy it to the site.
set -euo pipefail
cd "$(dirname "$0")"
if command -v uv >/dev/null 2>&1; then
  uv run --with matplotlib --with numpy python3 scripts/make_figures.py
else
  python3 scripts/make_figures.py
fi
pdflatex -interaction=nonstopmode -halt-on-error main.tex >/dev/null
bibtex main >/dev/null
pdflatex -interaction=nonstopmode -halt-on-error main.tex >/dev/null
pdflatex -interaction=nonstopmode -halt-on-error main.tex >/dev/null
cp main.pdf ../site/papers/memebench-compsac2027-draft.pdf
pdfinfo main.pdf | grep -E 'Pages|Page size'
