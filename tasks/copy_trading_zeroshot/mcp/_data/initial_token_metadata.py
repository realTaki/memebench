"""Common initial signal metadata, with independently proved transaction ordering.

The optional tiny historical launch proof pack resolves *only the current issued
signal*. It is evaluator-only and never an Agent dataset or enumerable tool.
"""
from functools import lru_cache
from hashlib import sha256
import json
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
def signal_metadata_proof_sha256():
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
