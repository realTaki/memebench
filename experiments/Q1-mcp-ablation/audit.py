"""Measure potential identity exposure on the fixed cohort before inference."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess

import pyarrow.parquet as pq

from policy import ARMS, mask_page
from tasks.copy_trading import CopyTrading
from tasks.copy_trading.mcp._data._history_layout import dataset_directory
from tasks.copy_trading.queue import task_queue

ROOT = Path(__file__).resolve().parents[2]
# SHA-256 of the ordered V8 sample IDs, one per line including the last LF.
COHORT = "8a0d4213a4d455ad7e883f902b3101816e953be36357193aa5abe0f64161cf51"

TOKENS = "c07c32663d56c9b7b1b97f609dde406eaf2c4a79c2816c3f6404566fc86dea8c"
METADATA = "7f21346eb107f878bf6c9359d63d9355015cf958261f5d4166b00cec4238ad4b"


def identity_rows(dataset, mints):
    """Evaluator only: require a unique issuance record for each sampled mint."""
    root = dataset_directory(dataset)
    with (root / "tokens/tokens.parquet").open("rb") as stream:
        if hashlib.sha256(stream.read()).hexdigest() != TOKENS:
            raise SystemExit("Expected the pinned Q1 issuance overlay; see Q1 README.")

    def selected(name, fields):
        table = pq.read_table(root / name / f"{name}.parquet",
                              columns=["token_address", *fields],
                              filters=[("token_address", "in", sorted(mints))])
        result = {row["token_address"]: row for row in table.to_pylist()}
        if len(result) != len(table) or set(result) != mints:
            raise SystemExit(f"Q1 requires exactly one {name} row per sampled mint.")
        return result

    tokens = selected("tokens", ["identity_source", "identity_launch_tx_id", "name", "symbol"])
    launches = selected("launches", ["launch_tx_id"])
    for mint, t in tokens.items():
        launch = launches[mint]
        if not (t["identity_source"] == "launch_tx" and launch["launch_tx_id"]
                and t["identity_launch_tx_id"] == launch["launch_tx_id"]):
            raise SystemExit("Q1 requires verified issuance records for all sampled mints.")
    return tokens


def check(dataset):
    task = CopyTrading.from_dataset(dataset)
    rows = task_queue(task, seed=42, count=200, paper_only=True)
    ids = "".join(r["sample_id"] + "\n" for r in rows)
    if len(rows) != 200 or hashlib.sha256(ids.encode()).hexdigest() != COHORT:
        raise SystemExit("Q1 requires the original ordered V8 paper cohort.")
    mints = {row["token_address"] for row in rows}
    catalog = identity_rows(dataset, mints)
    digest = hashlib.sha256()
    visible, missing = set(), {}
    for item, sample in enumerate(rows, 1):
        mint = sample["token_address"]
        t = catalog[mint]
        page = task.for_sample(sample)("token_metadata")
        digest.update(json.dumps(page, sort_keys=True, allow_nan=False).encode() + b"\n")
        pair = (t["name"], t["symbol"])
        observed = [(r.get("name"), r.get("symbol")) for r in page["rows"]]
        for arm in ARMS:
            projected = mask_page(arm, "token_metadata", page)
            exposed = [(r.get("name"), r.get("symbol")) for r in projected["rows"]]
            if arm == "no-name-symbol":
                expected = dict(page, rows=[dict(r, name=None, symbol=None) for r in page["rows"]])
                if projected != expected:
                    raise SystemExit("Identity mask changed fields or pagination beyond name and symbol.")
            elif exposed != observed:
                raise SystemExit("Unexpected identity difference across arms.")
        if all(pair) and observed == [pair]:
            visible.add(mint)
        elif not any(pair) and observed in ([], [(None, None)]):
            missing[item] = "no_displayable_issuance_text"
        else:
            raise SystemExit(f"Unexpected identity coverage or source mismatch at item {item}.")
    coverage = {"cases": len(rows), "both": len(rows) - len(missing),
                "mints": len(mints), "mints_with_both": len(visible),
                "missing_by_reason": dict(Counter(missing.values()))}
    if coverage["both"] != 198 or digest.hexdigest() != METADATA:
        raise SystemExit("Q1 requires the pinned 198/200 visible pairs and matching metadata pages.")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    receipt = {"code_commit": commit, "metadata_sha256": digest.hexdigest(), "tokens_sha256": TOKENS}
    return receipt, coverage, missing, [r["token_address"] for r in rows]
