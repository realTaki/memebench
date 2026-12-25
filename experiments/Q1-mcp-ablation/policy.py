"""Historical Q1 adapter reuses the single canonical pure evidence projection."""
from tasks.copy_trading_zeroshot.agent.contract import ROLE_TOOLS
from tasks.copy_trading_zeroshot.mcp.evidence_projection import (
    ARMS, IDENTITY, LIFECYCLE, BASIC_TOOLS, OVERVIEW_TIMING, PRESERVED, WITHHELD, mask_page,
)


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
