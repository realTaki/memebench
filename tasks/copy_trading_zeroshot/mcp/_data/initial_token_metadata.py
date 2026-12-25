"""Initial signal metadata from the official examples release.

V1 replay retains its pinned historical proof pack; V2 embeds the exact
point-in-time metadata in each official example, independent of seed or N.
"""
from functools import lru_cache
from hashlib import sha256
import json
import re
from pathlib import Path

import pyarrow as pa
import pyarrow.dataset as ds

from ._point_in_time import prior_token_rows
from ._history_layout import dataset_directory
from ._history import _cutoff_ticks
from .token_metadata import _launch_identity, escaped_launch_text
from ..evidence_projection import SIGNAL_IDENTITY_POLICY, SIGNAL_METADATA_SUPPLEMENT

INITIAL_METADATA_FIELDS = (
    "token_address", "name", "symbol", "launch_timestamp", "launch_block_id",
    "launch_tx_id", "creator_address", "pumpfun_pool_address",
    "description", "twitter", "telegram", "website", "uri",
)
def _supplement_path():
    return Path(__file__).resolve().parents[4] / SIGNAL_METADATA_SUPPLEMENT

@lru_cache(maxsize=1)
def signal_metadata_proof_sha256(examples_version=1):
    if examples_version == 2:
        from ...release import EXAMPLES_V2_SHA256
        return EXAMPLES_V2_SHA256
    if examples_version != 1:
        raise ValueError("Unknown examples version")
    path = _supplement_path()
    return sha256(path.read_bytes()).hexdigest() if path.is_file() else None

@lru_cache(maxsize=1)
def _supplement():
    path = _supplement_path()
    if not path.is_file():
        return {}
    doc = json.loads(path.read_bytes())
    if doc["schema"] != "memebench-launch-identity-supplement-v1":
        raise ValueError("Unexpected launch identity supplement")
    records = {}
    for row in doc["records"]:
        key = (row["token_address"], row["launch_tx_id"])
        if key in records or type(row["launch_block_id"]) is not int:
            raise ValueError("Ambiguous launch identity supplement")
        records[key] = row
    return records

def _supplement_pair(token, launch, trigger=None):
    row = _supplement().get((token, launch["launch_tx_id"]))
    if row is None or row["launch_block_id"] != launch["launch_block_id"]:
        return None, None
    if trigger is not None and trigger not in (row.get("identity_same_slot_later_tx_ids") or []):
        return None, None
    pair = (escaped_launch_text(row.get("name"), 256), escaped_launch_text(row.get("symbol"), 64))
    return pair, row.get("uri")

def initial_token_metadata(root, token_address, before, *, before_block, trigger_tx=None):
    """Original metadata before this signal, including proved earlier transaction order."""
    result = dict.fromkeys(INITIAL_METADATA_FIELDS)
    result["token_address"] = token_address
    fields = ["launch_timestamp", "launch_block_id", "launch_tx_id", "creator_address"]
    rows = prior_token_rows(root, "launches", token_address, before,
        timestamp="launch_timestamp", key="launch_tx_id", columns=fields,
        block="launch_block_id", before_block=before_block,
        optional_columns=["pumpfun_pool_address"])
    if rows.num_rows > 1:
        return result
    if rows.num_rows == 0:
        # Timestamp/block ties never open same-block raw history. Only a unique
        # launch with earlier block or verified predecessor transaction qualifies.
        data = ds.dataset(dataset_directory(root)/"launches"/"launches.parquet",format="parquet")
        stamp = data.schema.field("launch_timestamp").type
        at = pa.scalar(_cutoff_ticks(before, "ns"), type=pa.timestamp("ns",tz=stamp.tz))
        time, block = ds.field("launch_timestamp"), ds.field("launch_block_id")
        filt = ((ds.field("token_address")==token_address) & (time<=at) &
                (block>=0) & (block<=before_block) & ((time==at)|(block==before_block)))
        rows = data.to_table(columns=fields+[c for c in ("pumpfun_pool_address",) if c in data.schema.names],filter=filt)
        if rows.num_rows != 1:
            return result
    launch = rows.to_pylist()[0]
    same = launch["launch_block_id"] == before_block
    if same and (not trigger_tx or trigger_tx == launch["launch_tx_id"]):
        return result
    pair = _launch_identity(root, token_address, launch["launch_tx_id"],
                             same_block_trigger=trigger_tx if same else None)
    supplemental, uri = _supplement_pair(token_address,launch,trigger_tx if same else None)
    if same and not pair and not supplemental:
        return result
    if pair is not None and supplemental is not None and any(a != b for a,b in zip(pair,supplemental) if a is not None and b is not None):
        raise ValueError("Conflicting attested initial launch identities")
    if pair is None:
        pair = supplemental
    launch["launch_timestamp"] = launch["launch_timestamp"].isoformat()
    result.update(launch)
    if pair is not None:
        result["name"], result["symbol"] = pair
    result["uri"] = uri
    return result

def issued_initial_metadata(root, sample):
    """Read only the claimed sample's initial metadata, with V1 replay compatibility."""
    if "initial_token_metadata" not in sample:
        return initial_token_metadata(root, sample["token_address"], sample["first_buy_timestamp"],
            before_block=sample["first_buy_block_id"], trigger_tx=sample["first_trade"].get("transaction_id"))
    from datetime import datetime
    result = dict.fromkeys(INITIAL_METADATA_FIELDS)
    result["token_address"] = sample["token_address"]
    row = sample["initial_token_metadata"]
    if row is None:
        return result
    stamp = row["launch_timestamp"]
    if isinstance(stamp, str): stamp = datetime.fromisoformat(stamp)
    before = sample["first_buy_timestamp"]
    if isinstance(before, str): before = datetime.fromisoformat(before)
    block = row["launch_block_id"]
    trigger = sample["first_trade"]["transaction_id"]
    if not (stamp.tzinfo is not None and before.tzinfo is not None and stamp <= before
            and type(block) is int and 0 <= block <= sample["first_buy_block_id"]):
        raise ValueError("Initial metadata exceeds signal boundary")
    if block == sample["first_buy_block_id"]:
        if not (row["launch_tx_id"] != trigger and row.get("order_trigger_tx_id") == trigger
                and re.fullmatch(r"[0-9a-f]{64}",row.get("order_block_receipt_sha256") or "")
                and type(row.get("order_launch_index")) is int and type(row.get("order_trigger_index")) is int
                and row["order_launch_index"] < row["order_trigger_index"]):
            raise ValueError("Initial metadata lacks earlier same-slot proof")
    for key in ("launch_timestamp", "launch_block_id", "launch_tx_id", "creator_address", "pumpfun_pool_address"):
        result[key] = row[key]
    result["launch_timestamp"] = stamp.isoformat()
    if re.fullmatch(r"[0-9a-f]{64}",row.get("identity_receipt_sha256") or ""):
        result["name"] = escaped_launch_text(row.get("name"), 256)
        result["symbol"] = escaped_launch_text(row.get("symbol"), 64)
        result["uri"] = row.get("uri")
    elif any(row.get(key) is not None for key in ("name","symbol","uri")):
        raise ValueError("Unattested initial identity")
    return result
