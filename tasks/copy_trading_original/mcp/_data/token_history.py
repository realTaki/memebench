"""Public token history tool."""

import pyarrow as pa
import pyarrow.compute as pc

from ._history import HistoryReader
from ._history_layout import BLOCK


def token_history(reader, token_address, before, *, before_block=None):
    """Read swaps strictly before a timestamp and, optionally, before a block."""
    rows = reader.read_trading_history(token_address, before)
    if before_block is None:
        return rows
    cutoff = HistoryReader._block_cutoff(reader, before_block)
    return rows.filter(pc.fill_null(pc.less(rows[BLOCK], cutoff), False))
