"""Q1 one-category masks applied to valid MCP pages before citations."""
from tasks.copy_trading.agent.contract import ROLE_TOOLS, project_page

ARMS = ("full", "no-identity-text", "no-comments", "no-derived-finance", "no-basic-metadata")
IDENTITY = frozenset(("name", "symbol", "description", "twitter", "telegram", "website", "name_possibly_changed"))
LIFECYCLE = frozenset(("launch_block_id", "launch_timestamp", "launch_tx_id", "creator_address",
    "pumpfun_pool_address", "is_mutable", "offchain_metadata_immutable", "graduated",
    "graduated_time", "graduation_block_id", "seconds_to_graduation",
    "graduation_sol_amount_raw", "graduation_token_amount_raw",
    "has_twitter", "has_telegram", "has_website", "seconds_since_launch",
    "blocks_since_launch", "graduated_before_entry"))
BASIC_TOOLS = frozenset(("token_metadata", "token_launches", "token_market_summary", "timing_entry_context"))
PRESERVED = {
    "token_market_summary": LIFECYCLE,
    "timing_entry_context": LIFECYCLE | {"entry_amount_usd", "entry_unit_price_usd"},
}
EMPTY = {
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
    if name in EMPTY.get(arm, ()):
        return {"rows": [], "count": 0, "next_offset": None}
    if arm == "no-identity-text" and name == "token_metadata":
        keep = lambda k: k not in IDENTITY
    elif arm == "no-basic-metadata" and name in BASIC_TOOLS:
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
