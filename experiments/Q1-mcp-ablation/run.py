"""Q1 paired experiment: canonical Simple Luna with one evidence mask."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from policy import ARMS
from audit import check

RUNNER = ROOT / "benchmarks/copy_trading_zeroshot/simple-agent+GPT-6-Luna-Medium/run.sh"


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("arm", choices=ARMS)
    parser.add_argument("dataset", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--preview", action="store_true", help="Ordered queue only, no inference")
    mode.add_argument("--check", action="store_true", help="Check all masks and availability, no inference")
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--stop-offset", type=int, default=200)
    args = parser.parse_args()
    if not 0 <= args.offset <= args.stop_offset <= 200:
        parser.error("expected 0 <= offset <= stop-offset <= 200")
    cmd = [str(RUNNER), "--dataset", str(args.dataset.absolute()), "--seed", "42",
           "--count", "200", "--paper-only", "--case-timeout", "300",
           "--offset", str(args.offset), "--stop-offset", str(args.stop_offset)]
    if args.preview:
        os.execv(cmd[0], [*cmd, "--preview"])
    receipt, coverage, missing, _ = check(args.dataset)
    if args.check:
        print(json.dumps({**receipt, "availability": coverage, "missing": missing}))
        return
    env = dict(os.environ, MEMEBENCH_Q1_ARM=args.arm, MEMEBENCH_SIMPLE_AUTH="oauth")
    cmd += ["--local-trace", "--chart-diagnostics", "--adapter", str(HERE / "adapter.sh")]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True, env=env) as proc:
        for line in proc.stdout:
            row = json.loads(line)
            row["q1"] = {"arm": args.arm, **receipt}
            print(json.dumps(row, separators=(",", ":"), allow_nan=False), flush=True)
    sys.exit(proc.returncode)


if __name__ == "__main__":
    main()
