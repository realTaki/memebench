"""Native Q1 entry. Legacy adapter-based experiments are archived in Git history."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from native_entry import main

if __name__ == "__main__":
    main("Q1-mcp-ablation")
