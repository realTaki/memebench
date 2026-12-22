"""Case-scoped structured transport for the evaluator process."""

from mcp import types
from mcp.server import Server

from .intake import require

PROPERTIES = {
    "fit_history": {"offset": {"type": "integer", "minimum": 0}},
    "seal_fit": {"state": {"type": "object"}},
    "current_signal": {},
    "submit_follow": {"ordinal": {"type": "integer", "minimum": 1}, "follow": {"type": "boolean"}},
}


def create_stage_server(run):
    """Give only this server's connection to an isolated participant, never the runner object."""
    server = Server("memebench-copy-trading-v2")
    scope, names = run.scope(), run.tool_names()

    @server.list_tools()
    async def list_tools():
        if run.scope() != scope:
            return []
        return [types.Tool(name=name, description="Evaluator-bound Copy Trading V2 operation",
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
