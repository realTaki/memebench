"""Invented ZeroShot evidence fixture used by native Harbor qualification."""

import json
from .agent.contract import SHARED_TOOLS
from .mcp.schema import tool_specs

# One deliberately conflicting case: suspicious comments, but positive historical
# wallet returns and an above-threshold first purchase.
SIGNALS = {
    "coin": ("token_comment_bot", "bot_comment_count", 5),
    "wallet": ("wallet_rolling_returns", "mean_return", 1.12),
    "timing": ("timing_amount_quantity", "matched", True),
}


class SyntheticTask:
    """Stand-in for the trusted, dataset-backed task, serving observations only."""
    tool_schemas = tool_specs(SHARED_TOOLS)

    def __init__(self, bot_comments=5):
        self.signals = {**SIGNALS, "coin": (*SIGNALS["coin"][:2], bot_comments)}

    def __call__(self, name, *, limit=100, offset=0, **kwargs):
        rows = [{field: value} for tool, field, value in self.signals.values() if name == tool]
        return {"rows": rows[offset:offset+limit], "count": len(rows), "next_offset": None}

    def run_with_tool(self, callback, sample, *, role):
        return callback(system=role, user="An invented case.\nObservation: " + json.dumps(sample), tools=self)
