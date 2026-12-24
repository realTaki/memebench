#!/usr/bin/env python3
"""Download the shared MEMEBench release (no task examples)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tasks.input_releases import download_main, DATASET, VERSION, SHARED_DIR, SHARED_FILES, RECIPES

if __name__ == "__main__":
    download_main(__doc__, DATASET, VERSION, SHARED_DIR, SHARED_FILES, recipes=RECIPES)
