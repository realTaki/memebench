"""Read token transfers before a timestamp and optional block."""

from ._point_in_time import prior_token_rows

_COLUMNS = ["token_address", "block_id", "block_timestamp", "tx_id", "transfer_index",
            "from_address", "to_address", "token_amount_reported", "transfer_id"]


def token_transfers(root, token_address, before, *, before_block=None):
    """Return recorded transfers for the token, with strict cutoff bounds."""
    return prior_token_rows(root, "transfers", token_address, before,
                            timestamp="block_timestamp", key="transfer_id", columns=_COLUMNS,
                            block="block_id", before_block=before_block)
