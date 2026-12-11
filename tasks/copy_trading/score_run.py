"""Trusted evaluator: convert one full private V8 ledger to public aggregates."""
import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import subprocess

from jsonschema import Draft202012Validator

from .benchmark import Evaluation
from .queue import task_queue

SCHEMA_VERSION = "memebench.copy_trading.contribution.v1"
PREDICTION = "follow-bool-v1"
SCORING = "wallet-coin-replay-gross-buy-v1"
FIELDS = ("sample_id", "gross_buy_cost_usd", "gross_sell_proceeds_usd",
          "net_swap_cashflow_usd", "first_trade", "replay_status")
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SCHEMA = json.loads((HERE / "results.schema.json").read_text())


class ScoreError(ValueError):
    pass


def require(ok, message):
    if not ok:
        raise ScoreError(message)


def unique_object(items):
    x = dict(items)
    require(len(x) == len(items), "Duplicate JSON keys")
    return x


def load_json(raw):
    return json.loads(raw, object_pairs_hook=unique_object)


def check_configuration(meta):
    commit = meta["code_commit"]
    require(subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, stderr=subprocess.DEVNULL).strip() == commit,
            "Checked-out evaluator is not the declared commit")
    rel = Path(meta["configuration"]["path"])
    require(not rel.is_absolute() and ".." not in rel.parts and not str(rel).startswith("-"),
            "Configuration must be a publication-safe relative repository path")
    mode = subprocess.check_output(["git", "ls-tree", commit, "--", str(rel)], cwd=ROOT, text=True, stderr=subprocess.DEVNULL)
    require(mode.startswith(("100644 blob ", "100755 blob ")), "Configuration is not a tracked regular file")
    blob = subprocess.check_output(["git", "show", f"{commit}:{rel}"], cwd=ROOT, stderr=subprocess.DEVNULL)
    require(hashlib.sha256(blob).hexdigest() == meta["configuration"]["sha256"],
            "Configuration hash does not match the pinned commit")


def aggregate(data, decisions, meta):
    require(set(meta).isdisjoint({"metrics"}), "Input metadata must not contain metrics")
    validator = Draft202012Validator(SCHEMA)
    sample = {**meta, "metrics": {"scored_cases": 1, "followed_cases": 0, "gross_buy_usd": 0,
                                  "realized_pnl_usd": 0, "return_pct": None}}
    require(validator.is_valid(sample), "Metadata does not match results.schema.json")
    q = meta["queue"]
    require(meta["protocol"] == {"prediction": PREDICTION, "scoring": SCORING,
                                  "web_search": False, "point_in_time_tools": True},
            "Wrong prediction, scoring or evidence protocol")
    require(1 <= q["count"] <= 10_000, "Invalid queue size")
    check_configuration(meta)
    ev = Evaluation.from_dataset(data)
    require(ev.x is ev.y and set(FIELDS) <= set(ev.x.schema_arrow.names),
            "Economic scoring requires a canonical replay-ready dataset")
    roster = task_queue(ev, seed=q["seed"], count=q["count"], paper_only=q["paper_only"])
    require(len(decisions) == len(roster), "Ledger must cover the complete pinned queue")
    ranges = defaultdict(list)
    for ordinal, (item, decision) in enumerate(zip(roster, decisions), 1):
        require(isinstance(decision, dict) and type(decision.get("item")) is int and
                decision["item"] == ordinal and decision.get("sample_id") == item["sample_id"],
                f"Ledger does not match the pinned queue at item {ordinal}")
        status, follow = decision.get("status"), decision.get("follow")
        require((status == "answered" and type(follow) is bool) or
                (status == "timeout" and follow is False),
                f"Item {ordinal} has an unresolved execution failure; timeouts must be explicit skips")
        if "auth_mode" in decision:
            require(decision["auth_mode"] == meta["system"]["auth_mode"],
                    f"Authentication mode mismatch at item {ordinal}")
        group, offset, _ = ev.issued[item["sample_id"]]
        ranges[group].append((offset, item["sample_id"], follow))

    buys, values = [], []
    for group, members in ranges.items():
        table = ev.x.read_row_group(group, columns=list(FIELDS))
        rows = table.take([t[0] for t in members]).to_pylist()
        for (_, sid, follow), row in zip(members, rows):
            require(row["sample_id"].hex() == sid and row["replay_status"] == "reconciled",
                    "A queue item is not replayable under the pinned scoring rule")
            first = row["first_trade"]["amount_usd"]
            gross, sell, pnl = (row[k] for k in ("gross_buy_cost_usd", "gross_sell_proceeds_usd",
                                                "net_swap_cashflow_usd"))
            require(all(type(x) in (int, float) and math.isfinite(x) for x in (first, gross, sell, pnl))
                    and first > 0 and gross >= first * (1 - 1e-8) and sell >= 0
                    and math.isclose(sell - gross, pnl, rel_tol=1e-8, abs_tol=1e-7),
                    "Invalid replay economics")
            if follow:
                buys.append(gross / first)
                values.append(pnl / first)
    invest, pnl = math.fsum(buys), math.fsum(values)
    out = {**meta, "metrics": {
        "scored_cases": len(roster), "followed_cases": len(buys),
        "gross_buy_usd": invest, "realized_pnl_usd": pnl,
        "return_pct": 100 * pnl / invest if invest else None}}
    require(validator.is_valid(out), "Generated result violates the publication schema")
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset", type=Path, required=True)
    p.add_argument("--ledger", type=Path, required=True, help="Private normalized JSONL with one outcome per queue item")
    p.add_argument("--metadata", type=Path, required=True, help="Matching results.schema.json fields except metrics")
    p.add_argument("--output", type=Path, default=Path("results.json"))
    a = p.parse_args()
    try:
        with a.metadata.open("rb") as f:
            raw = f.read(65_537)
        require(len(raw) <= 65_536, "Metadata exceeds the receipt limit")
        meta = load_json(raw)
        rows = []
        with a.ledger.open("rb") as f:
            while line := f.readline(65_537):
                require(len(line) <= 65_536 and len(rows) < 10_000, "Ledger exceeds the receipt limits")
                if line.strip():
                    rows.append(load_json(line))
        result = aggregate(a.dataset, rows, meta)
        encoded = json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n"
        with a.output.open("x", encoding="utf-8") as f:
            f.write(encoded)
    except (ValueError, OSError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        # Error with fixed categories; report no metadata, sample fields, tokens or model output.
        if isinstance(exc, ScoreError):
            p.exit(1, f"Scoring stopped: {exc}\n")
        p.exit(1, "Scoring stopped: input, configuration or output unavailable\n")


if __name__ == "__main__":
    main()
