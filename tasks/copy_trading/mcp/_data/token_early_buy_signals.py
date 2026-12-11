

# Paper §4.3.1/Algorithm 1 defines a noncreator buy in the launch block; §4.3.2
# counts noncreator buys at deltas 1–5 inclusive. Authors meme_analyzer.py is
# looser on maker/creator and uses <5; this implementation follows the paper.# Paper: arXiv:2601.08641v3 Algorithms 1-2.
# Upstream: environ/meme_analyzer.py:173-185 and 247-272 (pinned copytrading).
# MEMEBench: use paper block boundaries and buyer exclusions, chosen in the
# frozen validation record; require decision-time evidence.

"""Point-in-time non-creator SOL buys at launch and in the next five blocks.

Use the paper's bundle and sniper predicates, not the old MemeAnalyzer
aggregate. The latter's bundle requires multiple swaps and accepts a
non-creator sell; its sniper rule uses delta < 5 (excluding delta == 0)
and does not exclude the creator. As in the original process_pumpfun
preprocessing, a buy goes from SOL to the target with nonzero amounts;
here SOL is matched by mint and amounts must be finite and positive.
A match is a swap observation, not an identification of a bot.
"""

import math

import pyarrow as pa
import pyarrow.compute as pc

from ._history import _NS_PER_TICK
from ._history_layout import BLOCK, INPUT, OUTPUT, TIME, TRADER
from .token_history import token_history
from .token_launches import token_launches

_SOL_MINT = "So11111111111111111111111111111111111111112"
_WINDOWS = (
    ("launch_block_non_creator_buy", 0, 0),
    ("first_five_blocks_non_creator_buy", 1, 5),
)
_SCHEMA = pa.schema([
    ("signal", pa.string()),
    ("matched", pa.bool_()),
    ("reason", pa.string()),
    ("first_block", pa.int64()),
    ("last_block", pa.int64()),
    ("export_window_bracketed", pa.bool_()),
    ("observed_buy_count", pa.int64()),
    ("observed_buyer_count", pa.int64()),
])


def _nonpositive_or_invalid(value):
    return value is not None and (not math.isfinite(value) or value <= 0)


def token_early_buy_signals(root, reader, token_address, before, *, before_block=None,
                            swaps=None, launches=None):
    """Return one row per paper predicate on the strict timestamp/block prefix.

    A positive observed buy makes that predicate true. Return false only
    when the canonical export starts before launch, a strictly prior token
    trade already lies beyond the window's final block, and no observed
    row with unknown fields could qualify. This brackets the window in the
    export; it does not establish complete chain-wide trade coverage.
    Otherwise no observed match is null (unknown), not false. Counts are
    observed lower bounds and are null when no single launch is known.
    """
    if launches is None:
        launches = token_launches(root, token_address, before, before_block=before_block)
    if len(launches) == 1:
        launch_block = launches["launch_block_id"][0].as_py()
        launched = launches["launch_timestamp"][0]
        creator = launches["creator_address"][0].as_py()
    else:
        launch_block, launched, creator = None, None, None
    if launch_block is None or not launched.is_valid or not creator:
        return pa.Table.from_pylist(
            [{"signal": signal, "reason": "launch_unavailable"} for signal, _, _ in _WINDOWS],
            schema=_SCHEMA,
        )

    export_starts = getattr(reader, "min_ts", ())
    covers_start = bool(export_starts) and (
        launched.value * _NS_PER_TICK[launched.type.unit]
        > export_starts[0] * _NS_PER_TICK[reader.timestamp_type.unit]
    )
    if token_address == _SOL_MINT:
        return pa.Table.from_pylist(
            [{"signal": signal, "reason": "token_is_sol_quote",
              "first_block": launch_block + low, "last_block": launch_block + high}
             for signal, low, high in _WINDOWS],
            schema=_SCHEMA,
        )

    columns = [TIME, BLOCK, TRADER, INPUT, OUTPUT, "input_amount", "output_amount"]
    has_after_fn = getattr(reader, "has_coin_trade_after_block", None)
    if swaps is not None:
        rows = swaps.select(columns)
        fast_bracket = False
    elif has_after_fn is not None and hasattr(reader, "read_trading_history_columns"):
        rows = token_history(reader, token_address, before, before_block=before_block,
                             columns=columns, max_block=launch_block + 5)
        fast_bracket = True
    else:
        rows = token_history(reader, token_address, before, before_block=before_block,
                             columns=columns)
        fast_bracket = False
    rows = rows.filter(pc.greater_equal(rows[TIME], launched))
    counts = [0, 0]
    buyers = [set(), set()]
    uncertain = [False, False]
    latest = launch_block
    for batch in rows.to_batches(max_chunksize=10_000):
        for row in batch.to_pylist():
            block = row[BLOCK]
            if block is not None:
                latest = max(latest, block)
                delta = block - launch_block
                if not 0 <= delta <= 5:
                    continue
                buckets = (0,) if delta == 0 else (1,)
            else:
                buckets = (0, 1)
            trader = row[TRADER]
            if (row[OUTPUT] != token_address or row[INPUT] not in (_SOL_MINT, None, "")
                    or trader == creator or _nonpositive_or_invalid(row["input_amount"])
                    or _nonpositive_or_invalid(row["output_amount"])):
                continue
            if (block is None or not trader or row[INPUT] != _SOL_MINT
                    or row["input_amount"] is None or row["output_amount"] is None):
                for bucket in buckets:
                    uncertain[bucket] = True
                continue
            bucket, = buckets
            counts[bucket] += 1
            buyers[bucket].add(trader)

    result = []
    for index, (signal, low, high) in enumerate(_WINDOWS):
        end = launch_block + high
        if latest > end:
            has_beyond = True
        elif fast_bracket and covers_start:
            has_beyond = has_after_fn(token_address, end, before, before_block=before_block,
                                      min_time=launched.as_py())
        else:
            has_beyond = False
        bracketed = covers_start and has_beyond
        if counts[index]:
            matched, reason = True, "observed_qualifying_buy"
        elif not bracketed:
            matched, reason = None, "early_window_not_bracketed"
        elif uncertain[index]:
            matched, reason = None, "incomplete_trade_fields"
        else:
            matched, reason = False, "no_qualifying_buy_in_bracketed_export"
        result.append({
            "signal": signal, "matched": matched, "reason": reason,
            "first_block": launch_block + low, "last_block": end,
            "export_window_bracketed": bracketed, "observed_buy_count": counts[index],
            "observed_buyer_count": len(buyers[index]),
        })
    return pa.Table.from_pylist(result, schema=_SCHEMA)
