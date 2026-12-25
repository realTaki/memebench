#!/usr/bin/env python3
"""Offline Kaggle release readiness; native trials use the Harbor entry."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
LOCAL_CASE_TIMEOUT = 300
class KitError(Exception):
    pass


def require(condition, message):
    if not condition:
        raise KitError(message)


def source(commit):
    require(re.fullmatch(r"[0-9a-f]{40}", commit), "Set the full lowercase Git commit SHA.")
    head = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, stderr=subprocess.DEVNULL, text=True
    ).strip()
    tracked = subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=no"],
        cwd=ROOT, stderr=subprocess.DEVNULL, text=True,
    )
    require(head == commit and not tracked, "Use a clean checkout at the declared commit.")
    require(Path(__file__).resolve() == ROOT / "kaggle-kit/run.py",
            "Use the runner from that checkout.")


def local_readiness(args):
    require(not Path("/kaggle/input").is_dir(), "Local readiness is not a Kaggle hosted run.")
    require(args.dataset and args.dataset_version == 1 and args.task_dataset_version == 1
            and args.count == 200, "Local readiness requires the two V1 inputs and the paper-200 cohort.")
    command = [sys.executable, "-I", "-B", str(ROOT / "kaggle-kit/local_readiness.py"),
               args.commit, str(args.dataset.absolute())]
    if args.task_dataset is not None:
        command.append(str(args.task_dataset.absolute()))
    # No inherited credentials, MCP endpoints, user site or Python path.
    env = {k: os.environ[k] for k in ("LANG", "LC_ALL") if k in os.environ}
    try:
        run = subprocess.run(command, cwd=ROOT, env=env, capture_output=True,
                             text=True, timeout=LOCAL_CASE_TIMEOUT, check=False)
    except subprocess.TimeoutExpired:
        raise KitError("Local readiness exceeded 300 seconds; no score exported.") from None
    require(run.returncode == 0, "Local readiness stopped during input, MCP or replay checks; no score exported.")
    try:
        receipt = json.loads(run.stdout)
        require(receipt["kind"] == "local-readiness" and receipt["code_commit"] == args.commit
                and receipt["ordinal"] == 1 and receipt["fixed_follow"] is True
                and receipt["model_calls"] == 0 and receipt["metrics"]["scored_cases"] == 1,
                "Local readiness returned an unexpected receipt; no score exported.")
    except (KeyError, TypeError, ValueError):
        raise KitError("Local readiness returned an invalid receipt; no score exported.") from None
    source(args.commit)
    print(json.dumps(receipt, sort_keys=True, allow_nan=False))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--commit", required=True)
    p.add_argument("--mode", choices=("local-readiness",), default="local-readiness")
    p.add_argument("--dataset", required=True, type=Path)
    p.add_argument("--dataset-version", type=int, default=1)
    p.add_argument("--task-dataset", type=Path)
    p.add_argument("--task-dataset-version", type=int, default=1)
    p.add_argument("--count", type=int, default=200)
    try:
        args = p.parse_args()
        source(args.commit)
        local_readiness(args)
    except KitError as e:
        p.exit(1, f"Kit stopped: {e}\n")
    except (OSError, ValueError, subprocess.CalledProcessError):
        p.exit(1, "Kit stopped: source or mounted data unavailable.\n")


if __name__ == "__main__":
    main()
