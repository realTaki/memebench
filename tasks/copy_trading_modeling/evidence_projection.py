"""Modeling Q1: mask only evaluator-supplied evidence, before writing files.

Full uses the original CutoffHistory unchanged. Restricted arms preserve the
as-of boundary, raw unrelated data, local analysis, and persistent fit/live
session. These are supplied-information, not information-theoretic, probes.
"""
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

import pyarrow as pa
from tasks.copy_trading_zeroshot.agent.contract import EvidenceWithheld
from tasks.copy_trading_zeroshot.mcp.evidence_projection import (
    ARMS, LIFECYCLE, WITHHELD_RECEIPT, mask_initial_metadata, mask_page,
)
from .history import CutoffHistory, HistoryCursorError

IDENTITY = {
    "tokens": frozenset(("name", "symbol")),
    "launches": frozenset(("launch_name", "launch_symbol")),
}
BASIC = {
    "launches": LIFECYCLE | {"graduation_tx_id"},
    "tokens": LIFECYCLE | {"created_timestamp", "update_authority", "identity_source",
                           "identity_launch_tx_id", "identity_same_slot_later_tx_ids"},
}


def projection_sha256():
    return sha256(Path(__file__).read_bytes()).hexdigest()


def validate_projection(arm="full", expected_sha256=None):
    if arm not in ARMS:
        raise ValueError("Unknown Modeling Q1 arm")
    digest = projection_sha256()
    if (arm != "full" and expected_sha256 != digest) or (
            expected_sha256 is not None and expected_sha256 != digest):
        raise ValueError("Modeling evidence projection source differs from job")
    return arm, digest


class ProjectedHistory(CutoffHistory):
    """Restricted native history. Same as-of filters and Parquet writer.

    For no-basic, launch time/block and creator are withheld. Do not return
    them via receipt cursor/timestamps or an address/time filtering oracle.
    The ordinary history chronology and token lookup remain usable, and the
    wire cursor is opaque while the original frontier checks still apply.
    """
    def __init__(self, root, cutoff, before_block=None, *, arm):
        if arm not in ARMS or arm == "full":
            raise ValueError("ProjectedHistory is only for a restricted arm")
        super().__init__(root, cutoff, before_block)
        self.arm = arm
        self._launch_cursors = {}

    def advance_bound(self, cutoff, before_block):
        super().advance_bound(cutoff, before_block)
        self._launch_cursors.clear()

    def _payload(self, f, g, rows, needed, selected, table, out_schema):
        page = super()._payload(f, g, rows, needed, selected, table, out_schema)
        hidden = (IDENTITY if self.arm == "no-name-symbol" else BASIC if self.arm == "no-basic-metadata" else {}).get(table, ())
        for key in hidden:
            if key in page.schema.names:
                idx = page.schema.get_field_index(key)
                page = page.set_column(idx, page.schema.field(idx), pa.nulls(page.num_rows, type=page.schema.field(idx).type))
        return page

    def _check_request(self, table, kwargs):
        if self.arm == "no-comments" and table == "replies":
            raise EvidenceWithheld
        if self.arm == "no-basic-metadata":
            if (table == "launches" and any(kwargs.get(k) is not None for k in ("wallet_address", "start", "stop"))) or (
                    table == "tokens" and kwargs.get("wallet_address") is not None):
                raise EvidenceWithheld

    def query(self, table, **kwargs):
        self._check_request(table, kwargs)
        return super().query(table, **kwargs)

    def query_artifact(self, root, table, **kwargs):
        try:
            self._check_request(table, kwargs)
        except EvidenceWithheld:
            return dict(WITHHELD_RECEIPT)
        opaque = self.arm == "no-basic-metadata" and table == "launches"
        if opaque and kwargs.get("cursor") is not None:
            try:
                kwargs["cursor"] = self._launch_cursors[kwargs["cursor"]]
            except KeyError:
                raise HistoryCursorError("History cursor belongs to a different query or issued signal; start a fresh query.") from None
        receipt = super().query_artifact(root, table, **kwargs)
        if opaque:
            receipt["page_min_timestamp"] = receipt["page_max_timestamp"] = None
            if receipt["next_cursor"] is not None:
                cursor = uuid4().hex
                self._launch_cursors[cursor] = receipt["next_cursor"]
                receipt["next_cursor"] = cursor
        return receipt


def history_for_arm(root, cutoff, before_block=None, *, arm="full"):
    if arm == "full":
        return CutoffHistory(root, cutoff, before_block)
    return ProjectedHistory(root, cutoff, before_block, arm=arm)


def initial_metadata(arm, metadata):
    return metadata if arm == "full" else mask_initial_metadata(arm, metadata)


def market_page(arm, name, page):
    try:
        return mask_page(arm, name, page)
    except EvidenceWithheld:
        return dict(WITHHELD_RECEIPT)
