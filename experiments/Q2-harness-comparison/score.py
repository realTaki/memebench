"""Score Q2 on the complete shared 200-case cohort with canonical replay."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
ARMS = ("simple-agent", "pi-agent-session", "codex-sdk")
CONFIGS = {arm: arm + "+GPT-6-Luna-Medium" for arm in ARMS}
from tasks.copy_trading_zeroshot.inputs import input_path
from tasks.copy_trading_zeroshot.release import dataset_identity
from tasks.copy_trading_zeroshot.score_run import aggregate, SCHEMA_VERSION, PREDICTION, SCORING, load_json


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dataset", type=Path)
    p.add_argument("log_dir", type=Path, help="Private ARM.jsonl files, one per tested arm")
    p.add_argument("--arms", nargs="+", choices=ARMS, default=ARMS)
    args = p.parse_args()
    input_path(args.dataset)
    if "simple-agent" not in args.arms or len(set(args.arms)) != len(args.arms):
        p.error("include one Simple control and use each arm at most once")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    meta = {
        "schema_version": SCHEMA_VERSION, "task": "copy_trading", "code_commit": commit,
        "dataset": dataset_identity(),
        "queue": {"seed": 42, "count": 200, "paper_only": True},
        "system": {"provider": "openai-codex", "requested_model": "gpt-6-luna",
                   "returned_model": None, "server_revision": None, "harness": "simple-agent",
                   "harness_version": commit, "reasoning_effort": "medium",
                   "auth_mode": "subscription_oauth"},
        "protocol": {"prediction": PREDICTION, "scoring": SCORING,
                     "web_search": False, "point_in_time_tools": True},
    }
    result, votes = {}, {}
    for arm in args.arms:
        with input_path(args.log_dir / f"{arm}.jsonl").open() as file:
            decisions = [load_json(line) for line in file]
        config = ROOT / "benchmarks/copy_trading_zeroshot" / CONFIGS[arm] / "config.json"
        arm_meta = {**meta, "system": {**meta["system"], "harness": arm},
                    "configuration": {"path": config.relative_to(ROOT).as_posix(),
                                      "sha256": hashlib.sha256(config.read_bytes()).hexdigest()}}
        m = aggregate(args.dataset, decisions, arm_meta)["metrics"]
        m["follow_rate_pct"] = 100 * m["followed_cases"] / m["scored_cases"]
        result[arm] = m
        votes[arm] = [r["follow"] for r in decisions]
    control = result["simple-agent"]
    for arm, m in result.items():
        if arm == "simple-agent":
            continue
        m["paired_flips"] = {
            "follow_to_skip": sum(a and not b for a, b in zip(votes["simple-agent"], votes[arm])),
            "skip_to_follow": sum(not a and b for a, b in zip(votes["simple-agent"], votes[arm])),
        }
        m["delta_vs_simple"] = {
            k: (m[k] - control[k]) if None not in (m[k], control[k]) else None
            for k in ("follow_rate_pct", "gross_buy_usd", "realized_pnl_usd", "return_pct")
        }
    del meta["system"]["harness"]
    print(json.dumps({"experiment": "Q2-harness-comparison", "metadata": meta, "arms": result},
                     indent=2, allow_nan=False))

if __name__ == "__main__":
    main()
