"""Read launch facts and the graduation status observable at the cutoff."""

import pyarrow as pa
import pyarrow.compute as pc

from ._history import _cutoff_ticks
from ._point_in_time import _I64_MAX, _I64_MIN, prior_token_rows

_COLUMNS = ["token_address", "launch_block_id", "launch_timestamp", "launch_tx_id",
            "creator_address"]


def token_launches(root, token_address, before, *, before_block=None, include_graduation_time=False):
    """Return launch facts with strict point-in-time graduation, never a future date.

    False means no graduation is observed before the cutoff in this export.
    Older exports without the required graduation columns return null.
    """
    rows = prior_token_rows(root, "launches", token_address, before,
                            timestamp="launch_timestamp", key="launch_tx_id", columns=_COLUMNS,
                            block="launch_block_id", before_block=before_block,
                            optional_columns=("graduated_time", "graduation_block_id"))
    if ("graduated_time" not in rows.column_names
            or before_block is not None and "graduation_block_id" not in rows.column_names):
        observed = pa.nulls(len(rows), type=pa.bool_())
    else:
        times = rows["graduated_time"]
        ticks = _cutoff_ticks(before, times.type.unit)
        if ticks <= _I64_MIN:
            observed = pa.array([False] * len(rows), type=pa.bool_())
        elif ticks > _I64_MAX:
            observed = pc.is_valid(times)
        else:
            observed = pc.fill_null(pc.less(times, pa.scalar(ticks, type=times.type)), False)
        if before_block is not None:
            blocks = rows["graduation_block_id"]
            earlier_block = pc.less(blocks, pa.scalar(before_block, type=blocks.type))
            observed = pc.and_(observed, pc.fill_null(earlier_block, False))
    result = rows.select(_COLUMNS).append_column("graduated", observed)
    if include_graduation_time:
        times = rows["graduated_time"] if "graduated_time" in rows.column_names else pa.nulls(len(rows))
        result = result.append_column("graduated_time", pc.if_else(observed, times, None))
    return result
