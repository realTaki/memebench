"""Historical legacy scorer (not native Harbor). Score Q3 on the complete shared 200-case cohort with canonical replay."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
ARMS = ("luna", "sol", "astra")
MODELS = {"luna": "gpt-6-luna", "sol": "gpt-6.2-sol", "astra": "gpt-6.3-astra"}
CONFIGS = {"luna": "simple-agent+GPT-6-Luna-Medium",
           "sol": "simple-agent+GPT-6.2-Sol-Medium",
           "astra": "simple-agent+GPT-6.3-Astra-Medium"}
from tasks.copy_trading_zeroshot.inputs import input_path
from tasks.copy_trading_zeroshot.release import dataset_identity
from tasks.copy_trading_zeroshot.score_run import aggregate, SCHEMA_VERSION, PREDICTION, SCORING, load_json


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dataset", type=Path)
    p.add_argument("log_dir", type=Path, help="Private ARM.jsonl files, one per tested arm")
    p.add_argument("--arms", nargs="+", choices=ARMS, default=ARMS)
    p.add_argument("--historical-legacy", action="store_true", help="Explicitly use a pinned historical checkout and legacy ledger, not native receipts")
    args = p.parse_args()
    if not args.historical_legacy:
        p.error("This is the legacy scorer; no complete native comparison is available. Use --historical-legacy only on the matching historical inputs.")
    input_path(args.dataset)
    if "luna" not in args.arms or len(set(args.arms)) != len(args.arms):
        p.error("include one Luna control and use each arm at most once")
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
        arm_meta = {**meta, "system": {**meta["system"], "requested_model": MODELS[arm]},
                    "configuration": {"path": config.relative_to(ROOT).as_posix(),
                                      "sha256": hashlib.sha256(config.read_bytes()).hexdigest()}}
        m = aggregate(args.dataset, decisions, arm_meta)["metrics"]
        m["follow_rate_pct"] = 100 * m["followed_cases"] / m["scored_cases"]
        result[arm] = m
        votes[arm] = [r["follow"] for r in decisions]
    control = result["luna"]
    for arm, m in result.items():
        if arm == "luna":
            continue
        m["paired_flips"] = {
            "follow_to_skip": sum(a and not b for a, b in zip(votes["luna"], votes[arm])),
            "skip_to_follow": sum(not a and b for a, b in zip(votes["luna"], votes[arm])),
        }
        m["delta_vs_luna"] = {
            k: (m[k] - control[k]) if None not in (m[k], control[k]) else None
            for k in ("follow_rate_pct", "gross_buy_usd", "realized_pnl_usd", "return_pct")
        }
    del meta["system"]["requested_model"]
    print(json.dumps({"experiment": "Q3-model-comparison", "metadata": meta, "models": MODELS, "arms": result},
                     indent=2, allow_nan=False))

if __name__ == "__main__":
    main()
