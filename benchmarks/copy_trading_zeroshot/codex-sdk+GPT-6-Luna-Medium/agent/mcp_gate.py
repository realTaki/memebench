"""Owner-bound MEMEBench MCP. Stdio is the only model-facing transport."""
import argparse
import asyncio
import json
from pathlib import Path

from mcp import types
from mcp.server import Server
from mcp.server.stdio import stdio_server

ROLES = ("coin", "wallet", "timing")
DELEGATE = "delegate_specialists"
PARENT_TOOL = types.Tool(
    name=DELEGATE,
    description=(
        "Consult one or more subagents in parallel on this case. For each task, choose the role and "
        "write the exact prompt/instructions that subagent will receive (including what to check, any "
        "context or follow-up questions, and any time budget you want it to follow). Each subagent "
        "runs in a fresh session with the case observation and all 18 read-only data tools. "
        "Returns results in request order."
    ),
    inputSchema={
        "type": "object",
        "properties": {
            "tasks": {
                "type": "array",
                "minItems": 1,
                "items": {
                    "type": "object",
                    "properties": {
                        "role": {"type": "string", "enum": list(ROLES)},
                        "prompt": {
                            "type": "string",
                            "minLength": 1,
                            "description": "The exact task prompt and instructions for this subagent.",
                        },
                    },
                    "required": ["role", "prompt"],
                    "additionalProperties": False,
                },
            }
        },
        "required": ["tasks"],
        "additionalProperties": False,
    },
)


async def rpc(path, tasks):
    reader, writer = await asyncio.open_unix_connection(path)
    try:
        writer.write((json.dumps(tasks, allow_nan=False) + "\n").encode())
        await writer.drain()
        data = await reader.read()  # The private broker closes after one reply.
        if not data:
            raise ValueError("delegation ended")
        obj = json.loads(data)
        if not isinstance(obj, list) or [r["role"] for r in obj] != [t["role"] for t in tasks]:
            raise ValueError("requested reports unavailable")
        return obj
    finally:
        writer.close()
        await writer.wait_closed()


async def run(server):
    async with stdio_server() as (reader,writer):
        await server.run(reader,writer,server.create_initialization_options())


def bound(role,cfg,binding,socket=None):
    # Public task endpoints are Python modules launched from the repository root.
    import os
    os.chdir(Path(__file__).resolve().parents[4])
    from tasks.copy_trading_zeroshot.agent.contract import ROLE_TOOLS,role_registry
    from tasks.copy_trading_zeroshot.agent.runner import NS, PARENT_POLICY, delegated_specs, tool_output
    from tasks.copy_trading_zeroshot.agent.prompts import case_observation
    from tasks.copy_trading_zeroshot.agent.mcp_client import with_roles

    # All bindings have the same case and menu. The coordinator uses a
    # separate connection to an existing endpoint, not a specialist session.
    endpoint = "coin" if role == "parent" else role

    async def body(handles):
        schemas={r:delegated_specs(role_registry(r,h)) for r,h in handles.items()}
        if any(h.observation.get("run_binding")!=binding or h.observation.get("role")!=r for r,h in handles.items()):
            raise ValueError("invalid canonical role seal")
        if role=="inventory":
            from tasks.copy_trading_zeroshot.mcp.server import MAX_PAGE_BYTES
            parent_observation = case_observation(handles["coin"].observation["user"])
            print(json.dumps({"binding":binding,"max_page_bytes":MAX_PAGE_BYTES,
                              "parent_observation":parent_observation,
                              "parent_policy":PARENT_POLICY + parent_observation,"roles":{
              r:{"system":h.observation["system"],"user":case_observation(h.observation["user"]),"tools":list(schemas[r].values())}
              for r,h in handles.items()}},allow_nan=False),flush=True)
            return
        server=Server("specialists" if role == "parent" else role)
        @server.list_tools()
        async def tools():
            return ([PARENT_TOOL] if role == "parent" else []) + [types.Tool(name=n,description=s["description"],inputSchema=s["input_schema"]) for n,s in schemas[endpoint].items()]
        @server.call_tool()
        async def call(name,arguments):
            if role == "parent" and name == DELEGATE:
                tasks = arguments.get("tasks") if isinstance(arguments, dict) else None
                if (not isinstance(tasks, list) or not tasks or
                        set(arguments) != {"tasks"} or
                        any(not isinstance(t, dict) or set(t) != {"role", "prompt"}
                            or t.get("role") not in ROLES
                            or not isinstance(t.get("prompt"), str) or not t["prompt"].strip()
                            for t in tasks)):
                    return types.CallToolResult(isError=True, content=[types.TextContent(
                        type="text",
                        text=json.dumps({"error": {"code": "invalid_delegation_args",
                                                   "hint": "Supply tasks as a non-empty list of {role, prompt} objects with role in coin/wallet/timing and non-empty prompt."}}),
                    )])
                reports = await rpc(socket, tasks)
                return [types.TextContent(type="text",text=json.dumps(reports,allow_nan=False))]
            if name not in schemas[endpoint]:
                raise ValueError("tool outside selected role")
            parts=await tool_output({"namespace":NS,"name":name,"arguments":json.dumps(arguments,allow_nan=False)},schemas[endpoint],handles[endpoint],delegated=True)
            if getattr(parts, "argument_rejected", False):
                # A rejected argument is feedback, not an observation.
                return types.CallToolResult(isError=True, content=[
                    types.TextContent(type="text", text=part["text"]) for part in parts])
            return [types.TextContent(type="text",text=p["text"]) if p["type"]=="input_text"
                    else types.ImageContent(type="image",mimeType="image/png",data=p["image_url"].split(",",1)[1])
                    for p in parts]
        await run(server)
    with_roles(Path(cfg),ROLES if role=="inventory" else (endpoint,),ROLE_TOOLS,body)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("role",choices=(*ROLES,"parent","inventory"))
    p.add_argument("config")
    p.add_argument("binding")
    p.add_argument("socket",nargs="?")
    a=p.parse_args()
    if (a.role=="parent") != bool(a.socket):
        p.error("Only the parent requires a delegation socket")
    bound(a.role,a.config,a.binding,a.socket)
