"""Trusted intake for the separate Copy Trading V2 task, never a participant tool."""

from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime, timezone
from hashlib import sha256
import hmac
import importlib.util
import json
import os
from pathlib import Path
import re
import stat
from typing import NamedTuple

import pyarrow as pa
import pyarrow.parquet as pq

from tasks.copy_trading.inputs import TASK_FILENAME, task_directory
from tasks.copy_trading.release import FILES, dataset_identity
from tasks.download_datasets import SAMPLE

COUNT = 200
FIT_NS = 1_800 * 10**9
LIVE_NS = 300 * 10**9
MANIFEST_LIMIT = 128 * 1024
TRADE = "trading/trading.parquet"
ID = "sample_id"
TIME = "first_buy_timestamp"
BLOCK = "first_buy_block_id"
PRIOR = "wallet_prior_tokens"
PAPER = "is_paper_sample"
ROW_FIELDS = {"ordinal", "row_group", "offset", "signal_time", "signal_block", "opaque_id_sha256"}
COMMIT = re.compile("[0-9a-f]{40}")
DIGEST = re.compile("[0-9a-f]{64}")
ROOT = Path(__file__).resolve().parents[2]


class Rejected(ValueError):
    """An evaluator admission or protocol rejection, without row identities."""


def require(ok, message):
    if not ok:
        raise Rejected(message)


def unique_pairs(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate JSON key")
    return result


def utc(value):
    require(isinstance(value, datetime) and value.tzinfo is not None, "expected timezone-aware event")
    return value.astimezone(timezone.utc)


def parse_time(value):
    require(type(value) is str, "expected ISO event time")
    return utc(datetime.fromisoformat(value))


class Mounts(NamedTuple):
    shared: Path
    task: Path
    hosted_readonly: bool


class Binding(NamedTuple):
    ordinal: int
    row_group: int
    offset: int
    time: datetime
    block: int
    sample_id: bytes


class Roster(NamedTuple):
    cutoff: datetime
    first_block: int
    bindings: tuple[Binding, ...]
    commitment: str


def resolve_mounts(shared, task=None, *, local_fixture=False):
    """Reuse the task's release verification. Hosted mode validates both original read-only mounts."""
    path = ROOT / "kaggle-kit" / "mount.py"
    require(path.resolve(strict=True) == path, "expected the checkout's regular mount resolver")
    spec = importlib.util.spec_from_file_location("_memebench_v2_release_mount", path)
    require(spec is not None and spec.loader is not None, "mount verification unavailable")
    resolver = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(resolver)
    history, task_mount = resolver.resolve_mount(shared, task, local=local_fixture)
    return Mounts(history, task_directory(history, task_mount), not local_fixture)


def read_manifest(path, expected_digest):
    """The evaluator supplies the separately approved digest; the manifest cannot approve itself."""
    require(type(expected_digest) is str and DIGEST.fullmatch(expected_digest), "missing trusted roster digest")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as file:
        meta = os.fstat(file.fileno())
        require(stat.S_ISREG(meta.st_mode) and meta.st_uid == os.geteuid() and not meta.st_mode & 0o077,
                "expected an owner-only regular roster")
        raw = file.read(MANIFEST_LIMIT + 1)
    require(len(raw) <= MANIFEST_LIMIT and hmac.compare_digest(sha256(raw).hexdigest(), expected_digest),
            "roster length or digest mismatch")
    data = json.loads(raw, object_pairs_hook=unique_pairs)
    require(type(data) is dict and data.get("schema") == "memebench-copy-trading-v2-roster-qualification/1",
            "unexpected roster schema")
    require(type(data.get("canonical_commit")) is str and COMMIT.fullmatch(data["canonical_commit"]),
            "missing qualification source commit")
    return data


def load_roster(mounts, manifest, expected_digest):
    """Read only five release metadata columns. Neither outcome columns nor trade payloads are read."""
    doc = read_manifest(manifest, expected_digest)
    cfg, cover = doc["selection"], doc["boundary"]
    require(cfg["count"] == COUNT and cfg["seed"] == 42 and cfg["fitted_labels"] is False
            and cfg["fit_seconds"] == FIT_NS // 10**9 and cfg["shared_live_seconds"] == LIVE_NS // 10**9,
            "roster timing, size, or supervision policy mismatch")
    require(doc["dataset"] == dataset_identity()
            and doc["structural_pins"] == {"examples_footer": FILES[SAMPLE][1], "trades_footer": FILES[TRADE][1]},
            "roster was not qualified for this input release")
    cutoff, first_block = parse_time(cover["T"]), cover["T_first_observed_swap_block"]
    require(type(first_block) is int and 0 <= first_block < 2**63
            and type(cover["pre_last_observed_swap_block"]) is int
            and 0 <= cover["pre_last_observed_swap_block"] < first_block, "invalid boundary blocks")
    samples = pq.ParquetFile(mounts.task / TASK_FILENAME)
    columns = {ID: pa.binary(16), TIME: pa.timestamp("ms", tz="UTC"), BLOCK: pa.int64(),
               PRIOR: pa.uint32(), PAPER: pa.bool_()}
    schema = samples.schema_arrow
    require(all(k in schema.names and schema.field(k).type == v for k, v in columns.items()),
            "release metadata schema mismatch")
    rows = doc["ordered_signals"]
    require(type(rows) is list and len(rows) == COUNT, "wrong roster cardinality")
    by_group = defaultdict(list)
    for i, row in enumerate(rows, 1):
        require(type(row) is dict and row.keys() == ROW_FIELDS and type(row["ordinal"]) is int
                and row["ordinal"] == i and type(row["signal_block"]) is int, "invalid roster row")
        g, offset = row["row_group"], row["offset"]
        require(type(g) is int and 0 <= g < samples.num_row_groups and type(offset) is int
                and 0 <= offset < samples.metadata.row_group(g).num_rows, "invalid row locator")
        by_group[g].append((i, offset, row))
    out = [None] * COUNT
    for g, members in by_group.items():
        page = samples.read_row_group(g, columns=list(columns))
        for i, offset, row in members:
            sample, timestamp, block, prior, paper = (page[k][offset].as_py() for k in columns)
            require(type(sample) is bytes and len(sample) == 16 and type(block) is int and block >= first_block
                    and block == row["signal_block"] and type(prior) is int and prior >= 16 and paper is True
                    and sha256(b"memebench-v2-id-v1\0" + sample).hexdigest() == row["opaque_id_sha256"],
                    "roster eligibility or source identity mismatch")
            timestamp = utc(timestamp)
            require(timestamp >= cutoff and timestamp == parse_time(row["signal_time"]), "signal cutoff mismatch")
            out[i - 1] = Binding(i, g, offset, timestamp, block, sample)
    require(len({(b.row_group, b.offset) for b in out}) == len({b.sample_id for b in out}) == COUNT,
            "duplicate roster identity")
    require(all(a.time <= b.time and a.block < b.block for a, b in zip(out, out[1:])), "out-of-order signals")
    order = sha256(b"memebench-v2-ordered-ids-v1\0" + b"".join(b.sample_id for b in out)).hexdigest()
    require(order == doc["ordered_identity_commitment"], "ordered roster commitment mismatch")
    return Roster(cutoff, first_block, tuple(out), expected_digest)


def read_pre_t_events(mounts, roster, *, limit=512):
    """Use only recorded trading event times and block numbers, not publication timestamps or labels."""
    require(type(limit) is int and 1 <= limit <= 4096, "invalid history size")
    f = pq.ParquetFile(mounts.shared / TRADE)
    columns = ["block_timestamp", "block_id"]
    t_index = f.schema.names.index(columns[0])
    by_block = {}
    for g in reversed(range(f.num_row_groups)):
        stats = f.metadata.row_group(g).column(t_index).statistics
        if stats and stats.has_min_max and stats.min >= roster.cutoff:
            continue
        page = f.read_row_group(g, columns=columns)
        for time, block in zip(page[columns[0]].to_pylist(), page[columns[1]].to_pylist(), strict=True):
            if time is None or type(block) is not int or not 0 <= block < roster.first_block:
                continue
            t = utc(time)
            if t < roster.cutoff:
                by_block[block] = max(t, by_block.get(block, t))
        if len(by_block) >= limit:
            break
    require(len(by_block) >= limit, "insufficient time-qualified fit events")
    return tuple((by_block[b], b) for b in sorted(by_block)[-limit:])


def main():
    parser = argparse.ArgumentParser(description="Verify the private Copy Trading V2 roster and input release.")
    parser.add_argument("--roster", type=Path, required=True)
    parser.add_argument("--roster-sha256", required=True)
    parser.add_argument("--shared", type=Path, required=True)
    parser.add_argument("--examples", type=Path)
    parser.add_argument("--local-fixture", action="store_true", help="runner-owned local release only; cannot verify hosting")
    args = parser.parse_args()
    try:
        mounts = resolve_mounts(args.shared, args.examples, local_fixture=args.local_fixture)
        roster = load_roster(mounts, args.roster, args.roster_sha256)
    except (TypeError, ValueError, OSError, KeyError) as exc:
        parser.error(str(exc) if isinstance(exc, Rejected) else "cannot verify the supplied inputs")
    print(json.dumps({"signals": len(roster.bindings), "fit_limit_seconds": FIT_NS // 10**9,
                      "shared_live_limit_seconds": LIVE_NS // 10**9, "hosted_readonly_mounts": mounts.hosted_readonly,
                      "outcome_columns_read": 0}, sort_keys=True))


if __name__ == "__main__":
    main()
