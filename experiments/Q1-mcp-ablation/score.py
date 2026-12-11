"""Score Q1 on the complete shared 200-case cohort with canonical replay."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from policy import ARMS
from tasks.copy_trading.score_run import aggregate, SCHEMA_VERSION, PREDICTION, SCORING, load_json


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dataset", type=Path)
    p.add_argument("log_dir", type=Path, help="Private ARM.jsonl files, one per tested arm")
    p.add_argument("--arms", nargs="+", choices=ARMS, default=ARMS)
    args = p.parse_args()
    if "full" not in args.arms or len(set(args.arms)) != len(args.arms):
        p.error("include one full control and use each arm at most once")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    config = HERE / "policy.py"
    meta = {
        "schema_version": SCHEMA_VERSION, "task": "copy_trading", "code_commit": commit,
        "dataset": {"ref": "takiwang/meme-bench", "version": 8},
        "queue": {"seed": 42, "count": 200, "paper_only": True},
        "configuration": {"path": config.relative_to(ROOT).as_posix(),
                          "sha256": hashlib.sha256(config.read_bytes()).hexdigest()},
        "system": {"provider": "openai-codex", "requested_model": "gpt-6-luna",
                   "returned_model": None, "server_revision": None, "harness": "simple-agent",
                   "harness_version": commit, "reasoning_effort": "medium",
                   "auth_mode": "subscription_oauth"},
        "protocol": {"prediction": PREDICTION, "scoring": SCORING,
                     "web_search": False, "point_in_time_tools": True},
    }
    result, votes = {}, {}
    for arm in args.arms:
        with (args.log_dir / f"{arm}.jsonl").open() as file:
            decisions = [load_json(line) for line in file]
        m = aggregate(args.dataset, decisions, meta)["metrics"]
        m["follow_rate_pct"] = 100 * m["followed_cases"] / m["scored_cases"]
        result[arm] = m
        votes[arm] = [r["follow"] for r in decisions]
    control = result["full"]
    for arm, m in result.items():
        if arm == "full":
            continue
        m["paired_flips"] = {
            "follow_to_skip": sum(a and not b for a, b in zip(votes["full"], votes[arm])),
            "skip_to_follow": sum(not a and b for a, b in zip(votes["full"], votes[arm])),
        }
        m["delta_vs_full"] = {
            k: (m[k] - control[k]) if None not in (m[k], control[k]) else None
            for k in ("follow_rate_pct", "gross_buy_usd", "realized_pnl_usd", "return_pct")
        }
    print(json.dumps({"experiment": "Q1-mcp-ablation", "metadata": meta, "arms": result},
                     indent=2, allow_nan=False))

if __name__ == "__main__":
    main()
