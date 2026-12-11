"""Public wallet history tool."""

import pyarrow as pa
import pyarrow.compute as pc

from ._history import HistoryReader
from ._history_layout import BLOCK


def wallet_history(reader, wallet_address, before, *, before_block=None, columns=None):
    """Read swaps strictly before a timestamp and, optionally, before a block."""
    projected = getattr(reader, 'get_history_of_trader_columns', None)
    if columns is not None and projected is not None:
        rows = projected(wallet_address, before, columns)
    else:
        rows = reader.get_history_of_trader(wallet_address, before)
        if columns is not None:
            rows = rows.select(columns)
    if before_block is None:
        return rows
    cutoff = HistoryReader._block_cutoff(reader, before_block)
    return rows.filter(pc.fill_null(pc.less(rows[BLOCK], cutoff), False))
