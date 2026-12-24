#!/usr/bin/env python3
"""Download Copy Trading task examples from their separate Kaggle release."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tasks.input_releases import download_main, SAMPLE, TASK_DATASET, TASK_VERSION, TASK_DIR

if __name__ == "__main__":
    download_main(__doc__, TASK_DATASET, TASK_VERSION, TASK_DIR, (Path(SAMPLE).name,))
