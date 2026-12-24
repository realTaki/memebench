"""Trusted ZeroShot roster, trial receipts and native Harbor batch reconciliation."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import os
import random
from pathlib import Path
import subprocess
import argparse

COUNT = 200
SEED = 42
SECONDS = 300
ROOT = Path(__file__).resolve().parents[2]


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def atomic_json(path, value):
    path = Path(path)
    pending = path.with_suffix(".partial")
    with os.fdopen(os.open(pending, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as stream:
        stream.write(encoded(value) + b"\n")
        stream.flush()
        os.fsync(stream.fileno())
    pending.replace(path)
    fd = os.open(path.parent, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def preflight(shared, examples, commit, seed=SEED, size=COUNT):
    from . import CopyTrading
    from .queue import task_queue
    from .release import verify_files, verify_cohort_data, receipt, ranked, dataset_identity
    verify_files(shared, examples)
    task = CopyTrading.from_dataset(shared, task_dataset=examples)
    rows = task_queue(task, seed=seed, count=size, paper_only=True)
    official = ranked(seed, size, True)
    if official:
        verify_cohort_data(task, rows, size)
    cases = []
    for ordinal, sample in enumerate(rows, 1):
        sid = sample["sample_id"]
        group, offset, _ = task.evaluation.issued[sid]
        cases.append({"item": ordinal, "sample_id": sid, "row_group": group, "offset": offset})
    doc = {"schema": "memebench-zeroshot-roster-v1", "commit": commit,
           "dataset": dataset_identity(), "seed": seed, "size": size, "paper_only": True,
           "release": receipt(commit, size) if official else None,
           "queue_sha256": sha256("".join(c["sample_id"] + "\n" for c in cases).encode()).hexdigest(),
           "cases": cases}
    return doc


def load_case(task, path, digest, ordinal):
    raw = Path(path).read_bytes()
    if len(raw) > 4*1024*1024 or sha256(raw).hexdigest() != digest:
        raise ValueError("Roster digest mismatch")
    doc = json.loads(raw)
    cases = doc["cases"]
    seed, size = doc["seed"], doc["size"]
    if (doc["schema"] != "memebench-zeroshot-roster-v1" or type(seed) is not int
            or type(size) is not int or not 1 <= size <= 10000 or len(cases) != size
            or not 1 <= ordinal <= size or len({c["sample_id"] for c in cases}) != size
            or cases[ordinal-1]["item"] != ordinal or doc["paper_only"] is not True):
        raise ValueError("Invalid issued roster")
    from .release import COHORTS, receipt, ranked, dataset_identity
    ordered = sha256("".join(c["sample_id"] + "\n" for c in cases).encode()).hexdigest()
    official = ranked(seed, size, True)
    if doc["queue_sha256"] != ordered or (official and ordered != COHORTS[size][1]):
        raise ValueError("Roster order does not match its declared queue")
    release = doc["release"]
    if (doc["dataset"] != dataset_identity()
            or release != (receipt(doc["commit"], size) if official else None)):
        raise ValueError("Roster release pins changed")
    row = cases[ordinal-1]
    sample = task.evaluation.issue_direct(row["row_group"], row["offset"], row["sample_id"])
    return sample, doc


def synthetic_id(seed, size, ordinal):
    selected = random.Random(seed).sample(range(1,size+1), size)[ordinal-1]
    return sha256(f"synthetic:{seed}:{selected}".encode()).hexdigest()[:32], selected


def synthetic_case(ordinal, shared, examples, seed=SEED, size=3):
    """Distinct invented observations/labels; never actual benchmark data."""
    from .synthetic_example import SyntheticTask
    data = json.loads((Path(shared) / "fixture.json").read_text())
    score = json.loads((Path(examples) / "fixture.json").read_text())
    if not 1 <= ordinal <= size:
        raise ValueError("Synthetic case ordinal outside declared size")
    sid, selected = synthetic_id(seed, size, ordinal)
    sample = data["sample"]
    sample["first_trade"] = {**sample["first_trade"], "amount_usd": 120 * selected}
    score.update(sample_id=sid, gross_buy_cost_usd=1,
                 gross_sell_proceeds_usd=selected + 1, net_swap_cashflow_usd=selected)
    return SyntheticTask(data["bot_comments"]), sample, score


def _instant(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def reconcile_trial(trial, record, *, timeout, expected, synthetic):
    """Use Harbor's phase timestamps and exception, not a second MCP timer."""
    if (record["item"] != expected["item"] or record["sample_id"] != expected["sample_id"]
            or record["release"] != expected["release"] or record["synthetic"] is not synthetic):
        raise ValueError("Trial identity/release mismatch")
    phase = trial["agent_execution"]
    start, finish = _instant(phase["started_at"]), _instant(phase["finished_at"])
    exc = (trial.get("exception_info") or {}).get("exception_type")
    if exc is not None and exc != "AgentTimeoutError":
        raise ValueError("Unresolved trial infrastructure/agent failure: " + str(exc))
    cutoff = min(finish, start + timedelta(seconds=timeout))
    answered = record["status"] == "submitted"
    submitted_at = _instant(record["submitted_at"]) if answered else None
    timely = answered and start <= submitted_at < cutoff
    if timely and type(record["follow"]) is bool:
        status, follow = "answered", record["follow"]
    elif exc == "AgentTimeoutError":
        status, follow = "timeout", False
    else:
        raise ValueError("Trial ended without a timely decision")
    return {"item": record["item"], "sample_id": record["sample_id"], "release": record["release"],
            "status": status, "follow": follow,
            "seconds": (submitted_at-start).total_seconds() if timely else timeout}


def reconcile_job(job, ordinals, *, roster=None, synthetic=False, entry=None, shared=None, examples=None,
                  seed=SEED, size=COUNT):
    """Require one resource-verified trial per dispatched ordinal before aggregation."""
    job = Path(job)
    profile = json.loads((job / "resources.json").read_text())
    if not profile["resource_limits_verified"]:
        raise ValueError("Resource profiles not verified")
    if synthetic:
        expected = {i: {"item": i, "sample_id": synthetic_id(seed,size,i)[0], "release": None} for i in ordinals}
    else:
        seed, size = roster["seed"], roster["size"]
        if ordinals != list(range(1,size+1)):
            raise ValueError("Real aggregation requires the complete requested queue")
        expected = {c["item"]: {**c, "release": roster["release"]} for c in roster["cases"]}
    rows, details = {}, []
    for directory in job.glob("*__*"):
        if not (directory / "result.json").is_file() or not (directory / "config.json").is_file():
            continue
        result = json.loads((directory / "result.json").read_text())
        ev = directory / "artifacts/evidence/result.json"
        record = json.loads(ev.read_text())
        i = record["item"]
        if i not in ordinals or i in rows or record["seed"] != seed or record["size"] != size:
            raise ValueError("Unexpected or duplicate case receipt")
        if not synthetic and record["roster_sha256"] != sha256((job/"private/roster.json").read_bytes()).hexdigest():
            raise ValueError("Trial belongs to another roster")
        reward = (result.get("verifier_result") or {}).get("rewards")
        if reward is None or reward["scored_cases"] != int(record["status"] == "submitted"):
            raise ValueError("Missing or inconsistent native verifier receipt")
        if not (directory / "resources.json").is_file():
            raise ValueError("Missing individual trial resource receipt")
        timeout = 8 if synthetic and i == 3 else SECONDS
        rows[i] = reconcile_trial(result, record, timeout=timeout, expected=expected[i], synthetic=synthetic)
        exit_code = directory/"agent/exit-code.txt"
        if exit_code.is_file() and exit_code.read_text().strip() != "0" and rows[i]["status"] != "timeout":
            raise ValueError("Agent exit was not successful")
        if not synthetic:
            meter=directory/"artifacts/evidence/provider.jsonl"
            observed=[json.loads(line) for line in meter.read_text().splitlines()]
            returned={r.get("model") for r in observed if r.get("event") in ("response.completed","response.done")}
            if rows[i]["status"]=="answered" and (not returned or not all(isinstance(m,str) and (m=="gpt-6-luna" or m.startswith("gpt-6-luna-20")) for m in returned)):
                raise ValueError("Answered trial lacks exact Luna identity")
            rows[i]["auth_mode"]="subscription_oauth"
        details.append({"item": i, "status": rows[i]["status"], "trial_id": result["id"],
                        "evidence_sha256": sha256(ev.read_bytes()).hexdigest()})
    if set(rows) != set(ordinals):
        raise ValueError("Incomplete batch: " + str(len(rows)) + "/" + str(len(ordinals)))
    ledger = [rows[i] for i in ordinals]
    private = job / "private"
    private.mkdir(mode=0o700, exist_ok=True)
    if not synthetic:
        # Use the original committed scorer, not Harbor's mean reward.
        from .score_run import evaluate
        from .release import dataset_identity
        if entry is None or "system" not in entry:
            raise ValueError("A verified provider/harness identity is required for ranking")
        configuration = Path(entry["configuration"])
        metadata = {
            "schema_version": "memebench.copy_trading.contribution.v1", "task": "copy_trading",
            "code_commit": roster["commit"], "dataset": dataset_identity(),
            "queue": {"seed": seed, "count": size, "paper_only": True},
            "configuration": {"path": str(configuration), "sha256": sha256((ROOT/configuration).read_bytes()).hexdigest()},
            "protocol": {"prediction": "follow-bool-v1", "scoring": "wallet-coin-replay-gross-buy-v1",
                         "web_search": False, "point_in_time_tools": True},
            "system": entry["system"],
        }
        result, _ = evaluate(shared, ledger, metadata, task_dataset=examples)
        atomic_json(job/"aggregate.json", result)
        metrics = result["metrics"]
    else:
        from .score_run import replay_metrics
        records = []
        for row in ledger:
            _, _, score = synthetic_case(row["item"], shared, examples, seed, size)
            score["sample_id"] = bytes.fromhex(score["sample_id"])
            records.append((row["sample_id"], row["follow"], score))
        metrics, _ = replay_metrics(records)
    atomic_json(private/"decisions.json", ledger)
    summary = {"synthetic": synthetic, "leaderboard_eligible": False, "official_cohort": not synthetic and roster["release"] is not None,
               "seed": seed, "size": size, "scored_cases": len(ledger), "metrics": metrics,
               "status_counts": {status: sum(r["status"] == status for r in ledger) for status in ("answered", "timeout")},
               "cases": sorted(details, key=lambda d: d["item"]),
               "ledger_sha256": sha256((private/"decisions.json").read_bytes()).hexdigest()}
    atomic_json(job/"batch-result.json", summary)
    return summary


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    q = sub.add_parser("preflight")
    q.add_argument("--shared", type=Path, required=True)
    q.add_argument("--examples", type=Path, required=True)
    q.add_argument("--commit", required=True)
    q.add_argument("--output", type=Path, required=True)
    q.add_argument("--seed", type=int, default=SEED)
    q.add_argument("--size", type=int, default=COUNT)
    q = sub.add_parser("reconcile")
    q.add_argument("--job", type=Path, required=True)
    q.add_argument("--ordinals", required=True)
    q.add_argument("--shared", type=Path, required=True)
    q.add_argument("--examples", type=Path, required=True)
    q.add_argument("--synthetic", action="store_true")
    q.add_argument("--seed", type=int, default=SEED)
    q.add_argument("--size", type=int, default=COUNT)
    q.add_argument("--entry", type=Path)
    a = p.parse_args()
    if a.command == "preflight":
        if subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip() != a.commit:
            p.error("Commit no longer matches checkout")
        doc = preflight(a.shared, a.examples, a.commit, a.seed, a.size)
        atomic_json(a.output, doc)
        print(json.dumps({"cases": a.size, "seed": a.seed, "queue_sha256": doc["queue_sha256"],
                          "metadata_sha256": (doc["release"] or {}).get("metadata_sha256"), "model_calls": 0}))
    else:
        ordinals = [int(i) for i in a.ordinals.split(",")]
        roster = None if a.synthetic else json.loads((a.job/"private/roster.json").read_text())
        entry = json.loads(a.entry.read_text()) if a.entry else None
        print(json.dumps(reconcile_job(a.job, ordinals, synthetic=a.synthetic, roster=roster, entry=entry,
                                       shared=a.shared, examples=a.examples, seed=a.seed, size=a.size), sort_keys=True))


if __name__ == "__main__":
    main()
