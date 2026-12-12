"""Q1 one-category masks applied to valid MCP pages before citations."""
from tasks.copy_trading.agent.contract import EvidenceWithheld, ROLE_TOOLS, project_page

ARMS = ("full", "no-name-symbol", "no-comments", "no-derived-finance", "no-basic-metadata")
IDENTITY = frozenset(("name", "symbol"))
LIFECYCLE = frozenset(("launch_block_id", "launch_timestamp", "launch_tx_id", "creator_address",
    "pumpfun_pool_address", "is_mutable", "offchain_metadata_immutable", "graduated",
    "graduated_time", "graduation_block_id", "seconds_to_graduation",
    "graduation_sol_amount_raw", "graduation_token_amount_raw",
    "has_twitter", "has_telegram", "has_website", "seconds_since_launch",
    "blocks_since_launch", "graduated_before_entry", "name_possibly_changed",
    "first_block", "last_block", "launch_block"))
BASIC_TOOLS = frozenset(("token_metadata", "token_launches", "token_market_summary", "timing_entry_context",
                         "token_early_buy_signals", "token_gradual_bundle_evidence"))
OVERVIEW_TIMING = frozenset(("range_start", "range_end", "n_time_slots", "minutes_per_display_slot",
                             "first_bucket_start", "last_bucket_start", "interval_seconds"))
PRESERVED = {
    "token_market_summary": LIFECYCLE | {"token_address"},
    "timing_entry_context": LIFECYCLE | {"entry_amount_usd", "entry_unit_price_usd"},
}
WITHHELD = {
    "no-comments": frozenset(("token_replies", "token_comment_bot")),
    "no-derived-finance": frozenset(("token_ohlcv", "token_candlestick_chart",
                                      "wallet_rolling_returns", "wallet_closed_projects",
                                      "wallet_open_positions")),
}


def mask_page(arm, name, raw, *, allow_reply_text=False):
    if arm not in ARMS:
        raise ValueError("Unknown Q1 arm")
    if arm == "full":
        return raw  # The canonical runner still validates/project-pages the control.
    page = project_page(name, raw, allow_reply_text=allow_reply_text)
    if name in WITHHELD.get(arm, ()):
        raise EvidenceWithheld
    if arm == "no-name-symbol" and name == "token_metadata":
        # Preserve the canonical null representation and every non-identity
        # field. A page consisting solely of an identity must disappear too:
        # the runner cites row counts even when it cannot cite free text.
        rows = [{k: None if k in IDENTITY else v for k, v in row.items()}
                for row in page["rows"]]
        if rows and not any(v is not None for row in rows for v in row.values()):
            return {"rows": [], "count": 0, "next_offset": None}
        return dict(page, rows=rows)
    if arm == "no-basic-metadata" and name == "token_candlestick_chart":
        # Overview windows start at launch; fixed windows are caller-specified.
        return dict(page, rows=[row if row.get("window_minutes") is not None else
                                {k: v for k, v in row.items() if k not in OVERVIEW_TIMING}
                                for row in page["rows"]])
    if arm == "no-basic-metadata" and name in BASIC_TOOLS:
        keep = lambda k: k not in LIFECYCLE
    elif arm == "no-derived-finance" and name in PRESERVED:
        keep = PRESERVED[name].__contains__
    else:
        return page
    return dict(page, rows=[{k: v for k, v in row.items() if keep(k)} for row in page["rows"]])


class MaskedHandle:
    def __init__(self, handle, role, arm):
        self._handle = handle
        self._arm = arm
        self.tool_schemas = handle.tool_schemas
        self.observation = handle.observation
        self._allowed = ROLE_TOOLS[role]

    async def call(self, name, **args):
        if name not in self._allowed:
            raise ValueError("Tool not assigned to this role")
        raw = await self._handle.call(name, **args)
        return mask_page(self._arm, name, raw,
                         allow_reply_text=self.observation["allow_reply_text"])


def wrap(arm, handles):
    if arm not in ARMS:
        raise ValueError("Unknown Q1 arm")
    return handles if arm == "full" else {
        role: MaskedHandle(h, role, arm) for role, h in handles.items()
    }
