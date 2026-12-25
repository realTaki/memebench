"""Common initial signal metadata, proving the launch before time AND block."""
from ._point_in_time import prior_token_rows
from .token_metadata import _launch_identity

from ..evidence_projection import SIGNAL_IDENTITY_POLICY
INITIAL_METADATA_FIELDS = (
    "token_address", "name", "symbol", "launch_timestamp", "launch_block_id",
    "launch_tx_id", "creator_address", "pumpfun_pool_address",
    "description", "twitter", "telegram", "website", "uri",
)

def initial_token_metadata(root, token_address, before, *, before_block):
    """Original launch evidence only; no later snapshot, graduation, or label."""
    result = dict.fromkeys(INITIAL_METADATA_FIELDS)
    result["token_address"] = token_address
    rows = prior_token_rows(root, "launches", token_address, before,
        timestamp="launch_timestamp", key="launch_tx_id",
        columns=["launch_timestamp", "launch_block_id", "launch_tx_id", "creator_address"],
        block="launch_block_id", before_block=before_block,
        optional_columns=["pumpfun_pool_address"])
    if rows.num_rows != 1:
        return result
    launch = rows.to_pylist()[0]
    launch["launch_timestamp"] = launch["launch_timestamp"].isoformat()
    result.update(launch)
    pair = _launch_identity(root, token_address, launch["launch_tx_id"])
    if pair is not None:
        result["name"], result["symbol"] = pair
    return result
