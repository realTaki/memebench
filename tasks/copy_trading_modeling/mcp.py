"""Case-scoped structured transport for the evaluator process."""

from mcp import types
from mcp.server import Server

from .fit_data import FIT_MAX_ROWS, FIT_PAGE
from .intake import require

PROPERTIES = {
    "fit_history": {"offset": {"type": "integer", "minimum": 0, "maximum": FIT_MAX_ROWS - 1,
                               "multipleOf": FIT_PAGE}},
    "seal_fit": {"state": {"type": "object"}},
    "current_signal": {},
    "submit_follow": {"ordinal": {"type": "integer", "minimum": 1}, "follow": {"type": "boolean"}},
}


DESCRIPTIONS = {
    "fit_history": ("Read a fixed pre-cutoff SOL swap history page. Start at offset 0 and follow "
                    "next_offset. Rows are recorded chain events, not historically published labels."),
    "seal_fit": "Seal the fit state once at least one history page has been opened.",
    "current_signal": "Read the one evaluator-bound current signal and sealed fit state.",
    "submit_follow": "Submit a single Boolean on the currently issued ordinal.",
}


def create_stage_server(run):
    """Give only this server's connection to an isolated participant, never the runner object."""
    server = Server("memebench-copy-trading-v2")
    scope, names = run.scope(), run.tool_names()

    @server.list_tools()
    async def list_tools():
        if run.scope() != scope:
            return []
        return [types.Tool(name=name, description=DESCRIPTIONS[name],
                           inputSchema={"type": "object", "properties": PROPERTIES[name],
                                        "required": list(PROPERTIES[name]), "additionalProperties": False})
                for name in names]

    @server.call_tool(validate_input=False)
    async def call_tool(name, arguments):
        try:
            require(name in names, "tool not assigned to this case")
            return types.CallToolResult(content=[],
                                        structuredContent={"result": run.dispatch_bound(scope, name, arguments)})
        except (ValueError, TypeError, OSError, KeyError):
            # Keep private source failures, identifiers and paths out of tool output.
            return types.CallToolResult(content=[types.TextContent(type="text", text="Not permitted.")],
                                        isError=True)

    return server
