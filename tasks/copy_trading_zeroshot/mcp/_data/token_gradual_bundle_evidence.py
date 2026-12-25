

# Paper §4.3.5 describes staggered buys/funding. Expose observed links and timing,
# not a bundle Boolean, traced SOL funding, or a common-ownership conclusion.# Paper: §4.3.5 describes staggered purchases and potentially layered funding.
# Upstream agent consumes a chart rather than a separately verified gradual-bundle label.
# MEMEBench: expose observed token-transfer/buy evidence only, never a
# binary identification or a claim about SOL funding.

"""Summarize point-in-time transfer links and staggered buys for one token."""

from __future__ import annotations

from collections import defaultdict
import math

import pyarrow as pa
import pyarrow.compute as pc

from ._history_layout import BLOCK, INPUT, OUTPUT, TIME, TRADER
from .token_history import token_history
from .token_launches import token_launches
from .token_transfers import token_transfers

_SOL = "So11111111111111111111111111111111111111112"
_RULE_VERSION = "gradual-bundle-evidence-v1"
_EXAMPLES = 5
_LINK = pa.struct([
    ("from_address", pa.string()),
    ("to_address", pa.string()),
    ("block_id", pa.int64()),
    ("transfer_id", pa.string()),
])
_SCHEMA = pa.schema([
    ("rule_version", pa.string()),
    ("status", pa.string()),
    ("launch_block", pa.int64()),
    ("observed_non_creator_buyer_count", pa.int64()),
    ("observed_eligible_transfer_count", pa.int64()),
    ("observed_linked_buyer_count", pa.int64()),
    ("observed_linked_groups_with_staggered_first_buys", pa.int64()),
    ("observed_linked_buyer_first_buy_block_min", pa.int64()),
    ("observed_linked_buyer_first_buy_block_max", pa.int64()),
    ("example_links", pa.list_(_LINK)),
])


def _positive(value):
    return value is not None and math.isfinite(value) and value > 0


def _rows(table, columns):
    for batch in table.select(columns).to_batches(max_chunksize=10_000):
        yield from batch.to_pylist()


def _after_launch(table, start_time, start_block):
    return table.filter(
        pc.and_(pc.greater_equal(table[TIME], start_time),
                pc.greater_equal(table[BLOCK], start_block))
    )


def token_gradual_bundle_evidence(root, reader, token_address, before, *, before_block=None,
                                  swaps=None, launches=None, transfers=None):
    """Return one row of observed evidence, never a confirmed gradual-bundle label.

    All evidence is prior to the requested time and block, when specified.
    For each non-creator buyer, consider its first observed positive SOL buy
    at or after launch. An eligible link is a positive target-token transfer
    between observed buyers or between the creator and an observed buyer.
    Exclude the launch signature and signatures of observed target-token
    swaps; missing signatures/blocks cannot support a link. Swaps missing from
    the export can still make an apparent standalone transfer ambiguous.

    Groups are connected components of these links, not identity clusters.
    A group is staggered when two of its buyers first bought in different
    blocks. Links may occur before or after a buy; they establish neither
    a funding sequence nor SOL funding nor shared ownership. The five example
    links favor staggered groups. A no-signal status means no qualifying
    pattern was observed in this export prefix, not the absence of a bot.
    """
    base = {"rule_version": _RULE_VERSION, "example_links": []}
    if launches is None:
        launches = token_launches(root, token_address, before, before_block=before_block)
    if len(launches) != 1:
        return pa.Table.from_pylist([dict(base, status="launch_unavailable")], schema=_SCHEMA)
    launch = launches.to_pylist()[0]
    creator = launch["creator_address"]
    start_block = launch["launch_block_id"]
    launch_tx = launch["launch_tx_id"]
    start_time = launches["launch_timestamp"][0]
    if not creator or start_block is None or not launch_tx or not start_time.is_valid:
        return pa.Table.from_pylist([dict(base, status="launch_unavailable")], schema=_SCHEMA)
    base["launch_block"] = start_block
    if token_address == _SOL:
        return pa.Table.from_pylist([dict(base, status="token_is_sol_quote")], schema=_SCHEMA)

    if transfers is None:
        transfers = token_transfers(root, token_address, before, before_block=before_block)
    transfers = _after_launch(transfers, start_time, start_block)
    swap_columns = (TIME, BLOCK, TRADER, INPUT, OUTPUT, "input_amount", "output_amount", "tx_id")
    if swaps is None:
        swaps = token_history(reader, token_address, before, before_block=before_block, columns=swap_columns)
    candidate_signatures = {x for x in pc.unique(transfers["tx_id"]).to_pylist() if x}
    observed_swap_signatures = set()
    first_buy = {}
    for row in _rows(swaps, swap_columns):
        # Exclude a known swap signature even if its fields are incomplete.
        if row["tx_id"] in candidate_signatures:
            observed_swap_signatures.add(row["tx_id"])
        trader, block, stamp = row[TRADER], row[BLOCK], row[TIME]
        if (not trader or trader == creator or block is None or block < start_block or
                stamp is None or stamp < launch["launch_timestamp"] or row[INPUT] != _SOL or
                row[OUTPUT] != token_address or not _positive(row["input_amount"]) or
                not _positive(row["output_amount"])):
            continue
        first_buy[trader] = min(first_buy.get(trader, block), block)

    parent = {}
    sizes = {}

    def find(wallet):
        while parent[wallet] != wallet:
            parent[wallet] = parent[parent[wallet]]
            wallet = parent[wallet]
        return wallet

    def join(a, b):
        for wallet in (a, b):
            if wallet not in parent:
                parent[wallet] = wallet
                sizes[wallet] = 1
        a, b = find(a), find(b)
        if a == b:
            return
        if sizes[a] < sizes[b]:
            a, b = b, a
        parent[b] = a
        sizes[a] += sizes[b]

    transfer_columns = (BLOCK, "from_address", "to_address", "tx_id",
                        "token_amount_reported", "transfer_id")

    def eligible_links():
        for row in _rows(transfers, transfer_columns):
            a, b, signature = row["from_address"], row["to_address"], row["tx_id"]
            if (not a or not b or a == b or not signature or signature == launch_tx or
                    signature in observed_swap_signatures or not _positive(row["token_amount_reported"])):
                continue
            if (a in first_buy or a == creator) and (b in first_buy or b == creator):
                yield row

    links_count = 0
    for row in eligible_links():
        join(row["from_address"], row["to_address"])
        links_count += 1

    blocks_by_group = defaultdict(set)
    linked_blocks = []
    for address in parent:
        if address in first_buy:
            block = first_buy[address]
            blocks_by_group[find(address)].add(block)
            linked_blocks.append(block)
    staggered = {group for group, blocks in blocks_by_group.items() if len(blocks) > 1}

    examples = []
    for row in eligible_links():
        if staggered and find(row["from_address"]) not in staggered:
            continue
        examples.append({key: row[key] for key in ("from_address", "to_address", BLOCK, "transfer_id")})
        if len(examples) == _EXAMPLES:
            break

    return pa.Table.from_pylist([dict(
        base,
        status=("staggered_linked_buys_observed" if staggered else "no_staggered_linked_buys_observed"),
        observed_non_creator_buyer_count=len(first_buy),
        observed_eligible_transfer_count=links_count,
        observed_linked_buyer_count=len(linked_blocks),
        observed_linked_groups_with_staggered_first_buys=len(staggered),
        observed_linked_buyer_first_buy_block_min=min(linked_blocks, default=None),
        observed_linked_buyer_first_buy_block_max=max(linked_blocks, default=None),
        example_links=examples,
    )], schema=_SCHEMA)
