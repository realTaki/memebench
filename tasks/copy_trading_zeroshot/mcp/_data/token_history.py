"""Public token history tool."""

import pyarrow as pa
import pyarrow.compute as pc

from ._history import HistoryReader
from ._history_layout import BLOCK


def token_history(reader, token_address, before, *, before_block=None, columns=None, max_block=None):
    """Read swaps strictly before a timestamp and, optionally, before a block."""
    projected = getattr(reader, 'read_trading_history_columns', None)
    if columns is not None and projected is not None:
        rows = projected(token_address, before, columns, max_block=max_block)
    else:
        rows = reader.read_trading_history(token_address, before)
        if columns is not None:
            rows = rows.select(columns)
    if before_block is None:
        return rows
    cutoff = HistoryReader._block_cutoff(reader, before_block)
    return rows.filter(pc.fill_null(pc.less(rows[BLOCK], cutoff), False))
