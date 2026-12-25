"""Transfer-linked group scores for observed bump activity on one token."""

# Paper §4.3.3 Algorithm 3 tests per wallet at >=50. Follow authors
# meme_analyzer.py:474–536 instead: pool transfer-linked traders, concatenate
# their visible swaps and test strict >50. This is not the historic single-wallet flag.

from collections import defaultdict, deque
from itertools import groupby
import math

import pyarrow as pa

from ._history_layout import BLOCK, INPUT, OUTPUT, TRADER
from .token_history import token_history
from .token_launches import token_launches
from .token_transfers import token_transfers

_SOL_MINT = "So11111111111111111111111111111111111111112"
_THRESHOLD = 50.0
_MIGRATOR = "39azUYFWPz3VHgKCf3VChUwbpURdCHRxjWVowf5jUJjg"
# Oct 28 validation selected the whole per-wallet >=50 variant. The Nov 30
# switch (e433a4d) followed the author implementation, not a matched threshold retest.
_RULE = "bump_merged_gt50_v1"
_SCOPE = "observed_sol_swaps_and_token_links_before_cutoff"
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
    ("highest_scored_group", pa.list_(pa.string())),
    ("scored_group_count", pa.int64()),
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


def _score(member_histories):
    amounts = [event[3] for history in member_histories for event in history]
    if not _possible_flip(amounts):
        flips = 0
    else:
        ordered = []
        for events in member_histories:
            if any(event[0] is None or event[0] < 0 for event in events):
                return None
            for _, members in groupby(sorted(events, key=lambda event: event[0]),
                                      key=lambda event: event[0]):
                block = _in_block(list(members))
                if block is None:
                    return None
                ordered.extend(block)
        flips = sum(first == -second for first, second in zip(ordered, ordered[1:]))
    signed_net = math.fsum(amounts)
    return flips / (abs(signed_net) + 1.0), flips, signed_net


def _links(transfers, swap_ids, launch, launch_makers):
    graduation = launch.get("graduated_time")
    for batch in transfers.to_batches(max_chunksize=10_000):
        for row in batch.to_pylist():
            sender, receiver = row["from_address"], row["to_address"]
            signature = row["tx_id"]
            if (not sender or not receiver or _MIGRATOR in (sender, receiver)
                    or not signature or signature in swap_ids
                    or (graduation is not None and row["block_timestamp"] >= graduation)):
                continue
            yield sender, receiver
    # MemeAnalyzer._merge_traders appends synthetic maker -> creator links
    # after real transfers when the launch block has multiple eligible swaps.
    creator = launch.get("creator_address")
    if creator and len(launch_makers) > 1:
        for maker in launch_makers:
            if maker and maker != creator:
                yield maker, creator


def _wallet_groups(traders, links):
    # Preserve upstream's sender-group + receiver-group concatenation even
    # when a transfer-only intermediary connects two trading wallets.
    owners = {wallet: deque([wallet]) for wallet in traders}
    for sender, receiver in links:
        for wallet in (sender, receiver):
            if wallet not in owners:
                owners[wallet] = deque([wallet])
        left, right = owners[sender], owners[receiver]
        if left is right:
            continue
        if len(left) >= len(right):
            keep, move = left, right
            keep.extend(move)
        else:
            keep, move = right, left
            keep.extendleft(reversed(move))
        for wallet in move:
            owners[wallet] = keep
    for wallet, members in owners.items():
        if members[0] == wallet and any(w in traders for w in members):
            yield list(members)


def token_bump_evidence(root, reader, token_address, before, *, before_block=None,
                        swaps=None, launches=None, transfers=None):
    """Return one summary row per token for the strict decision-time prefix.

    Paper/code discrepancy: arXiv:2601.08641v3 Algorithm 3 scores each
    address separately and uses >= 50. Here we follow the authors' code
    (reference/copytrading @ b1cb1bc, environ/meme_analyzer.py,
    _merge_traders, Trader.wash_trading, _wash_trade): merge linked
    addresses, concatenate member swap histories sender group first,
    and require a score strictly > 50. An adjacent opposite-direction
    pair of equal token quantities counts once. Divide the count by
    abs(net quantity across all group swaps) + 1. Transfers link members
    but supply no buy/sell quantity. A group can include a paid KOL.

    The benchmark uses only visible swaps and links before both cutoffs.
    It preserves the existing within-wallet order checks. An unresolved
    order can leave a group unscored. Any known hit makes the token
    positive. A negative result requires scoring all observed groups.
    """
    result = dict(rule=_RULE, scope=_SCOPE, threshold=_THRESHOLD, matched=None,
                  eligible_swap_count=0, observed_wallet_count=0, scored_wallet_count=0,
                  ambiguous_order_wallet_count=0, incomplete_wallet_count=0,
                  unattributed_row_count=0, scored_group_count=0)
    if token_address == _SOL_MINT:
        return pa.Table.from_pylist([{**result, "reason": "token_is_sol_quote"}], schema=_SCHEMA)

    table = swaps if swaps is not None else token_history(reader, token_address, before, before_block=before_block)
    if launches is None:
        launches = token_launches(root, token_address, before, before_block=before_block,
                                  include_graduation_time=True)
    launch = launches.to_pylist()[0] if len(launches) == 1 else {}
    launch_makers = []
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
            if row[BLOCK] is not None and row[BLOCK] == launch.get("launch_block_id"):
                launch_makers.append(wallet)
            wallets[wallet].append((row[BLOCK], row["tx_id"], row["log_index"],
                                    sign * amount, row.get(_TX_INDEX)))
            result["eligible_swap_count"] += 1

    traders = wallets.keys() | incomplete
    result["observed_wallet_count"] = len(traders)
    best_group, best_score = None, None
    if transfers is None:
        transfers = token_transfers(root, token_address, before, before_block=before_block)
    links = _links(transfers, set(table["tx_id"].unique().to_pylist()), launch, launch_makers)
    for group in _wallet_groups(traders, links):
        trading_members = [wallet for wallet in group if wallet in traders]
        if incomplete.intersection(group):
            result["incomplete_wallet_count"] += len(trading_members)
            continue
        try:
            scored = _score([wallets[wallet] for wallet in trading_members])
        except OverflowError:
            result["incomplete_wallet_count"] += len(trading_members)
            continue
        if scored is None:
            result["ambiguous_order_wallet_count"] += len(trading_members)
            continue
        result["scored_wallet_count"] += len(trading_members)
        result["scored_group_count"] += 1
        if best_score is None or scored[0] > best_score[0] or (
            scored[0] == best_score[0] and group < best_group
        ):
            best_group, best_score = group, scored

    if best_score is not None:
        result.update(highest_scored_group=best_group,
                      highest_scored_wallet=best_group[0] if len(best_group) == 1 else None,
                      highest_score=best_score[0],
                      highest_score_flip_count=best_score[1],
                      highest_score_signed_net_quantity=best_score[2])
    if best_score is not None and best_score[0] > _THRESHOLD:
        result.update(matched=True, reason="observed_group_threshold_exceeded")
    elif result["incomplete_wallet_count"] or result["unattributed_row_count"]:
        result["reason"] = "incomplete_trade_fields"
    elif result["ambiguous_order_wallet_count"]:
        result["reason"] = "unverified_within_block_order"
    elif best_score is None:
        result["reason"] = "no_observed_eligible_swaps"
    else:
        result.update(matched=False, reason="no_group_threshold_exceeded_in_observed_prefix")
    return pa.Table.from_pylist([result], schema=_SCHEMA)
