"""Historical legacy scorer (not native Harbor). Score Q1 on the complete shared 200-case cohort with canonical replay."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from policy import ARMS
from audit import check
from paired import paired_summary
from tasks.copy_trading_zeroshot.inputs import input_path
from tasks.copy_trading_zeroshot.release import dataset_identity
from tasks.copy_trading_zeroshot.score_run import evaluate, SCHEMA_VERSION, PREDICTION, SCORING, load_json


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
    if "full" not in args.arms or len(set(args.arms)) != len(args.arms):
        p.error("include one full control and use each arm at most once")
    receipt, coverage, missing, mints = check(args.dataset)
    commit = receipt["code_commit"]
    config = HERE / "policy.py"
    meta = {
        "schema_version": SCHEMA_VERSION, "task": "copy_trading", "code_commit": commit,
        "dataset": dataset_identity(),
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
    result, votes, sensitivity = {}, {}, {}
    for arm in args.arms:
        with input_path(args.log_dir / f"{arm}.jsonl").open() as file:
            decisions = [load_json(line) for line in file]
        if any(row.get("q1") != {"arm": arm, **receipt} for row in decisions):
            p.error(f"{arm}: wrong arm, code or metadata; start a fresh matched run")
        scored, replay = evaluate(args.dataset, decisions, meta)
        m = scored["metrics"]
        m["follow_rate_pct"] = 100 * m["followed_cases"] / m["scored_cases"]
        result[arm] = m
        votes[arm] = [r["follow"] for r in decisions]
        if arm in ("full", "no-name-symbol"):
            keep = [i for i in range(len(replay)) if i + 1 not in missing]
            invested = math.fsum(replay[i]["invested_usd"] for i in keep)
            pnl = math.fsum(replay[i]["pnl_usd"] for i in keep)
            n = sum(votes[arm][i] for i in keep)
            sensitivity[arm] = {
                "scored_cases": len(keep), "followed_cases": n,
                "follow_rate_pct": 100 * n / len(keep), "gross_buy_usd": invested,
                "realized_pnl_usd": pnl, "return_pct": 100 * pnl / invested if invested else None,
            }
    control = result["full"]
    for arm, m in result.items():
        if arm == "full":
            continue
        m["uncertainty"] = paired_summary(mints, votes["full"], votes[arm], replay)
        m["paired_flips"] = {
            "follow_to_skip": sum(a and not b for a, b in zip(votes["full"], votes[arm])),
            "skip_to_follow": sum(not a and b for a, b in zip(votes["full"], votes[arm])),
        }
        m["delta_vs_full"] = {
            k: (m[k] - control[k]) if None not in (m[k], control[k]) else None
            for k in ("follow_rate_pct", "gross_buy_usd", "realized_pnl_usd", "return_pct")
        }
    print(json.dumps({"experiment": "Q1-mcp-ablation", "metadata": meta,
                      "metadata_sha256": receipt["metadata_sha256"], "tokens_sha256": receipt["tokens_sha256"],
                      "availability": coverage, "arms": result,
                      "visible_pair_sensitivity": sensitivity if "no-name-symbol" in args.arms else None},
                     indent=2, allow_nan=False))

if __name__ == "__main__":
    main()
