"""Observed single-wallet bump signal; never a general wash-trading label."""

from collections import defaultdict
from itertools import groupby
import math

import pyarrow as pa

from ._history_layout import BLOCK, INPUT, OUTPUT, TRADER
from .token_history import token_history

_SOL_MINT = "So11111111111111111111111111111111111111112"
_THRESHOLD = 50.0
_RULE = "bump_single_ge50_v1"
_SCOPE = "observed_sol_swap_prefix"
_COLUMNS = [BLOCK, TRADER, INPUT, OUTPUT, "tx_id", "log_index",
            "input_amount", "output_amount"]
# Intentionally not inferred from ts, IDs, or Parquet row order. A future
# dataset may add this column only for a verified transaction order.
_TX_INDEX = "transaction_index"
_SCHEMA = pa.schema([
    ("rule", pa.string()),
    ("scope", pa.string()),
    ("matched", pa.bool_()),
    ("reason", pa.string()),
    ("threshold", pa.float64()),
    ("eligible_swap_count", pa.int64()),
    ("observed_wallet_count", pa.int64()),
    ("scored_wallet_count", pa.int64()),
    ("ambiguous_order_wallet_count", pa.int64()),
    ("incomplete_wallet_count", pa.int64()),
    ("unattributed_row_count", pa.int64()),
    ("highest_scored_wallet", pa.string()),
    ("highest_score", pa.float64()),
    ("highest_score_flip_count", pa.int64()),
    ("highest_score_signed_net_quantity", pa.float64()),
])


def _positive(amount):
    return amount is not None and math.isfinite(amount) and amount > 0


def _possible_flip(amounts):
    amounts = set(amounts)
    return any(-amount in amounts for amount in amounts)


def _in_transaction(events):
    if len({event[3] for event in events}) == 1:
        return [event[3] for event in events]
    indices = [event[2] for event in events]
    if any(i is None or i < 0 for i in indices) or len(set(indices)) != len(indices):
        return None
    return [event[3] for event in sorted(events, key=lambda event: event[2])]


def _in_block(events):
    if len({event[3] for event in events}) == 1:
        # Every feasible ordering yields the same signed sequence.
        return [event[3] for event in events]
    txs = defaultdict(list)
    for event in events:
        if not event[1]:
            return None
        txs[event[1]].append(event)
    if len(txs) == 1:
        return _in_transaction(events)
    orders = {}
    for tx, legs in txs.items():
        indices = {event[4] for event in legs}
        if len(indices) != 1:
            return None
        order, = indices
        if order is None or order < 0:
            return None
        orders[tx] = order
    if len(set(orders.values())) != len(orders):
        return None
    amounts = []
    for tx in sorted(txs, key=orders.__getitem__):
        txn = _in_transaction(txs[tx])
        if txn is None:
            return None
        amounts.extend(txn)
    return amounts


def _score(events):
    # If no observed quantity occurs with both signs, no order can flip.
    amounts = [event[3] for event in events]
    if not _possible_flip(amounts):
        flips = 0
    else:
        if any(event[0] is None or event[0] < 0 for event in events):
            return None
        ordered = []
        for _, members in groupby(sorted(events, key=lambda event: event[0]),
                                  key=lambda event: event[0]):
            block = _in_block(list(members))
            if block is None:
                return None
            ordered.extend(block)
        flips = sum(first == -second for first, second in zip(ordered, ordered[1:]))
    signed_net = math.fsum(amounts)
    return flips / (abs(signed_net) + 1.0), flips, signed_net


def token_bump_evidence(root, reader, token_address, before, *, before_block=None):
    """Return one summary row per token for the strict decision-time prefix.

    Following arXiv:2601.08641v3 §4.3.3 and the selected MEMEBench
    validation variant, buy/sell quantities are signed target-token
    amounts. A flip is an adjacent pair of equal magnitude and opposite
    direction. Score = flips / (abs(total signed position change) + 1)
    per wallet, with >= 50 a hit. Alg. 3's printed loop only sums through
    the penultimate swap; the selected implementation uses all swaps,
    as does the upstream balance. No transfer-based wallet merging.
    Only SOL-pair swaps are eligible, matching source preprocessing.

    The table describes the observed swap prefix, not proven wash trades
    or complete chain coverage. If order cannot be established, a
    wallet is conservatively unscored whenever there is a pair that
    could flip, even if some permutations might give the same score.
    A known hit is sufficient even if other wallets cannot
    be scored. False means no qualifying observed wallet after all
    relevant observed wallets were scored; no eligible data is unknown.
    """
    result = dict(rule=_RULE, scope=_SCOPE, threshold=_THRESHOLD, matched=None,
                  eligible_swap_count=0, observed_wallet_count=0, scored_wallet_count=0,
                  ambiguous_order_wallet_count=0, incomplete_wallet_count=0,
                  unattributed_row_count=0)
    if token_address == _SOL_MINT:
        return pa.Table.from_pylist([{**result, "reason": "token_is_sol_quote"}], schema=_SCHEMA)

    table = token_history(reader, token_address, before, before_block=before_block)
    order_column = (_TX_INDEX in table.column_names
                    and pa.types.is_integer(table.schema.field(_TX_INDEX).type))
    columns = _COLUMNS + ([_TX_INDEX] if order_column else [])
    wallets = defaultdict(list)
    incomplete = set()
    for batch in table.select(columns).to_batches(max_chunksize=10_000):
        for row in batch.to_pylist():
            source, dest = row[INPUT], row[OUTPUT]
            if dest == token_address and source in (_SOL_MINT, None, ""):
                quote, target, sign = "input", "output", 1
            elif source == token_address and dest in (_SOL_MINT, None, ""):
                quote, target, sign = "output", "input", -1
            else:
                continue
            # Zero legs are excluded by the archived preprocessing.
            quote_amount, amount = row[f"{quote}_amount"], row[f"{target}_amount"]
            if quote_amount == 0 or amount == 0:
                continue
            wallet = row[TRADER]
            if not wallet:
                result["unattributed_row_count"] += 1
                continue
            if row[f"{quote}_token_address"] != _SOL_MINT or not (
                _positive(amount) and _positive(quote_amount)
            ):
                incomplete.add(wallet)
                continue
            wallets[wallet].append((row[BLOCK], row["tx_id"], row["log_index"],
                                    sign * amount, row.get(_TX_INDEX)))
            result["eligible_swap_count"] += 1

    result["observed_wallet_count"] = len(wallets.keys() | incomplete)
    best_wallet, best_score = None, None
    for wallet, events in wallets.items():
        if wallet in incomplete:
            continue
        try:
            scored = _score(events)
        except OverflowError:
            incomplete.add(wallet)
            continue
        if scored is None:
            result["ambiguous_order_wallet_count"] += 1
            continue
        result["scored_wallet_count"] += 1
        if best_score is None or scored[0] > best_score[0] or (
            scored[0] == best_score[0] and wallet < best_wallet
        ):
            best_wallet, best_score = wallet, scored

    result["incomplete_wallet_count"] = len(incomplete)
    if best_score is not None:
        result.update(highest_scored_wallet=best_wallet, highest_score=best_score[0],
                      highest_score_flip_count=best_score[1],
                      highest_score_signed_net_quantity=best_score[2])
    if best_score is not None and best_score[0] >= _THRESHOLD:
        result.update(matched=True, reason="observed_wallet_threshold_met")
    elif incomplete or result["unattributed_row_count"]:
        result["reason"] = "incomplete_trade_fields"
    elif result["ambiguous_order_wallet_count"]:
        result["reason"] = "unverified_within_block_order"
    elif best_score is None:
        result["reason"] = "no_observed_eligible_swaps"
    else:
        result.update(matched=False, reason="no_wallet_threshold_met_in_observed_prefix")
    return pa.Table.from_pylist([result], schema=_SCHEMA)
