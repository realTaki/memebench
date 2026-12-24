"""Use the canonical Simple Luna adapter with one frozen Q1 projection."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from policy import ARMS, wrap

if __name__ == "__main__":
    arm = os.environ.get("MEMEBENCH_Q1_ARM")
    if arm not in ARMS or os.environ.get("MEMEBENCH_SIMPLE_AUTH") != "oauth":
        sys.exit("Q1 requires a registered treatment and subscription OAuth")
    path = ROOT / "benchmarks/copy_trading_zeroshot/simple-agent+GPT-6-Luna-Medium/agent/adapter.py"
    spec = spec_from_file_location("canonical_simple", path)
    adapter = module_from_spec(spec)
    spec.loader.exec_module(adapter)
    adapter.main(wrap_handles=lambda handles: wrap(arm, handles))
