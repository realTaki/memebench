

# The paper anchors to first trade (Table 1); authors ml_features.py can use first swap.
# This benchmark anchors to the first BUY, excludes equal timestamps and the trigger block.# Paper: Table 1 anchors context to the trader's first trade.
# Upstream: scripts/ml_features.py joins several token flags from precomputed
# snapshots and allows the first-positive comment at the trigger.
# MEMEBench: keep the trigger in the sample. Historical rows must be strictly
# before its timestamp AND block when the table has both.

"""Shared read-only cutoff and projection helpers."""

from ._history_layout import dataset_directory

import pyarrow as pa
import pyarrow.dataset as ds

from ._history import _cutoff_ticks, _validate_address

_I64_MIN = -(2**63)
_I64_MAX = 2**63 - 1


def prior_token_rows(root, table, token, before, *, timestamp, key, columns,
                     block=None, before_block=None, optional_columns=(), sort_rows=True):
    _validate_address(token)
    dataset = ds.dataset(dataset_directory(root) / table / f"{table}.parquet", format="parquet")
    columns = list(columns) + [name for name in optional_columns if name in dataset.schema.names]
    dtype = dataset.schema.field(timestamp).type
    ticks = _cutoff_ticks(before, dtype.unit)
    time_field = ds.field(timestamp)
    filt = (ds.field("token_address") == token) & time_field.is_valid()
    if ticks <= _I64_MIN:
        return pa.Table.from_batches([], schema=pa.schema([dataset.schema.field(name) for name in columns]))
    if ticks <= _I64_MAX:
        filt &= time_field < pa.scalar(ticks, type=dtype)
    if before_block is not None:
        if block is None or type(before_block) is not int or not 0 <= before_block <= _I64_MAX:
            raise ValueError("before_block must be a nonnegative int64 block")
        filt &= ds.field(block) < pa.scalar(before_block, type=dataset.schema.field(block).type)
    rows = dataset.to_table(columns=columns, filter=filt)
    return rows.sort_by([(timestamp, "ascending"), (key, "ascending")]) if sort_rows else rows
