"""Offline reconciliation of a Kaggle raw parent run and a trusted V2 host ledger."""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import stat

from .intake import COUNT, DIGEST, FIT_NS, LIVE_NS, Rejected, parse_time, read_manifest, require, unique_pairs
from .session import FIRST_SIGNAL_GRACE_NS

CAPTURE_SCHEMA = "memebench-copy-trading-v2-hosted-evidence/1"
V2_NAMES = {"copy-trading-v2", "MEMEBench - Copy Trading - V2"}
RAW_COMPLETED = "BENCHMARK_TASK_RUN_STATE_COMPLETED"
RAW_ERRORED = "BENCHMARK_TASK_RUN_STATE_ERRORED"
RAW_LIMIT = 32 * 1024 * 1024
LEDGER_LIMIT = 512 * 1024


def private_json(path, limit):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as file:
        mode = os.fstat(file.fileno())
        require(stat.S_ISREG(mode.st_mode) and mode.st_uid == os.geteuid()
                and not mode.st_mode & 0o077, "expected a private regular evidence file")
        raw = file.read(limit + 1)
    require(len(raw) <= limit, "host evidence exceeds its file bound")
    def invalid(_):
        raise Rejected("non-finite JSON value")
    doc = json.loads(raw, object_pairs_hook=unique_pairs, parse_constant=invalid)
    require(type(doc) is dict, "expected one evidence object")
    return doc, sha256(raw).hexdigest()


def timestamp_ns(value):
    require(type(value) is int and 0 <= value < 2**63, "invalid host monotonic timestamp")
    return value


def digest(value):
    return type(value) is str and DIGEST.fullmatch(value) is not None


def checked_parent(parent):
    require(type(parent) is dict and parent.keys() == {"field", "value"}
            and parent["field"] in ("pyRunId", "id"), "invalid parent identity")
    key, ident = parent["field"], parent["value"]
    require((type(ident) is str and 1 <= len(ident) <= 200 and ident.strip() == ident
             and ident.isascii() and ident.isprintable() and ident.lower() != "unknown")
            or (key == "id" and type(ident) is int and 0 < ident < 2**63),
            "parent run has no usable provider identifier")
    return parent


def provider_run(raw):
    """Bind to the raw Kaggle parent itself, never to a converted trial or a dataset wrapper."""
    require(not {"schema_version", "trial_uri", "trajectory_id", "trial_name"} & raw.keys(),
            "expected original Kaggle .run.json, not ATIF or TrialResult")
    task = raw.get("taskVersion")
    require(type(task) is dict and type(task.get("name")) is str and task["name"] in V2_NAMES,
            "raw run is not the dedicated Copy Trading V2 task")
    require(raw.get("subruns", []) == [], "independent dataset rows are not a V2 session")
    require(parse_time(raw.get("startTime")) <= parse_time(raw.get("endTime")), "invalid raw run interval")
    key = "pyRunId" if "pyRunId" in raw else "id"
    return checked_parent({"field": key, "value": raw.get(key)})


def approved_cases(roster):
    rows = roster.get("ordered_signals")
    require(type(rows) is list and len(rows) == COUNT, "wrong hosted roster cardinality")
    ids = {}
    for i, row in enumerate(rows, 1):
        require(type(row) is dict and type(row.get("ordinal")) is int and row["ordinal"] == i
                and digest(row.get("opaque_id_sha256")), "invalid hosted roster identity")
        ids[i] = row["opaque_id_sha256"]
    require(len(set(ids.values())) == COUNT, "duplicate hosted roster identity")
    return ids


def audit(raw, ledger, roster, roster_digest):
    """Check owner-produced evidence, not an independently trusted clock or isolation boundary."""
    parent = provider_run(raw)
    require(ledger.keys() == {
        "schema", "parent_run", "roster_sha256", "fit_start_ns", "fit_seal_ns",
        "fit_state_sha256", "live_start_ns", "live_deadline_ns", "watchdog_observed_ns", "cases",
    } and ledger["schema"] == CAPTURE_SCHEMA, "invalid hosted V2 ledger envelope")
    require(checked_parent(ledger["parent_run"]) == parent
            and ledger["roster_sha256"] == roster_digest, "host evidence is not bound to this raw run and roster")
    start, seal, first, deadline = (timestamp_ns(ledger[k]) for k in
                                   ("fit_start_ns", "fit_seal_ns", "live_start_ns", "live_deadline_ns"))
    require(start <= seal <= first < min(start + FIT_NS, seal + FIRST_SIGNAL_GRACE_NS)
            and deadline == first + LIVE_NS, "fit, first signal or shared deadline mismatch")
    state = ledger["fit_state_sha256"]
    require(digest(state), "missing durable fit state digest")
    rows = ledger["cases"]
    expected = approved_cases(roster)
    require(type(rows) is list and len(rows) == COUNT, "all 200 terminal case slots must be accounted for")
    by_id = {}
    for row in rows:
        require(type(row) is dict and row.keys() == {
            "ordinal", "case_id_sha256", "parent_run", "state_sha256", "issued_ns", "durable_ns", "status",
        }, "unexpected case evidence fields")
        ordinal, identity = row["ordinal"], row["case_id_sha256"]
        require(type(ordinal) is int and ordinal in expected and identity == expected[ordinal]
                and identity not in by_id, "unknown or duplicate case identity")
        require(checked_parent(row["parent_run"]) == parent, "case came from a different parent run")
        by_id[identity] = row

    watchdog = ledger["watchdog_observed_ns"]
    timeout = watchdog is not None
    if timeout:
        require(timestamp_ns(watchdog) >= deadline, "watchdog precedes the shared deadline")
    previous = first
    counts = {"accepted": 0, "timed_out": 0, "not_issued": 0}
    closed_slots = False
    for ordinal, identity in expected.items():
        row = by_id[identity]
        status = row["status"]
        if closed_slots or status == "not_issued":
            require(timeout and ordinal != 1 and status == "not_issued"
                    and all(row[key] is None for key in ("issued_ns", "durable_ns", "state_sha256")),
                    "invalid unissued case or work attempted after timeout")
            closed_slots = True
            counts["not_issued"] += 1
            continue
        issued = timestamp_ns(row["issued_ns"])
        require(previous <= issued < deadline and (ordinal != 1 or issued == first)
                and row["state_sha256"] == state, "case order, live start, or sealed state mismatch")
        if status == "timed_out":
            require(row["durable_ns"] is None and timeout,
                    "timeout lacks a consistent watchdog or contains a late result")
            closed_slots = True
            counts["timed_out"] += 1
        else:
            require(status == "accepted", "unknown case terminal state")
            durable = timestamp_ns(row["durable_ns"])
            require(issued <= durable < deadline, "case was not durable before the shared deadline")
            previous = durable
            counts["accepted"] += 1
    if timeout:
        require(closed_slots and raw.get("state") == RAW_ERRORED, "timed-out ledger conflicts with raw run state")
    else:
        require(watchdog is None and raw.get("state") == RAW_COMPLETED and not raw.get("errorMessage"),
                "completed ledger conflicts with raw run state")
    return {"cases": COUNT, **counts, "single_parent_reconciled": True, "one_fit_state_reconciled": True,
            "shared_live_seconds": LIVE_NS // 10**9, "complete_ledger": not timeout}


def main():
    parser = argparse.ArgumentParser(description="Reconcile private Kaggle V2 host receipts offline.")
    for option in ("raw-run", "ledger", "roster"):
        parser.add_argument("--" + option, type=Path, required=True)
    parser.add_argument("--roster-sha256", required=True)
    parser.add_argument("--raw-run-sha256", required=True)
    parser.add_argument("--ledger-sha256", required=True)
    args = parser.parse_args()
    try:
        require(args.raw_run.name.endswith(".run.json"), "use the original Kaggle .run.json")
        raw, raw_digest = private_json(args.raw_run, RAW_LIMIT)
        require(digest(args.raw_run_sha256) and raw_digest == args.raw_run_sha256,
                "raw Kaggle run digest mismatch")
        ledger, ledger_digest = private_json(args.ledger, LEDGER_LIMIT)
        require(digest(args.ledger_sha256) and ledger_digest == args.ledger_sha256,
                "private host ledger digest mismatch")
        roster = read_manifest(args.roster, args.roster_sha256)
        receipt = audit(raw, ledger, roster, args.roster_sha256)
    except (ValueError, OSError, TypeError, KeyError, RecursionError) as exc:
        parser.error(str(exc) if isinstance(exc, Rejected) else "cannot validate the supplied evidence")
    print(json.dumps(receipt, sort_keys=True))
    return 0 if receipt["complete_ledger"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
