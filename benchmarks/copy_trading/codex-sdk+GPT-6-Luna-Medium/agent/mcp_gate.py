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
    description="Consult the selected analysts about this case.",
    inputSchema={"type":"object","properties":{"roles":{"type":"array","minItems":1,
                 "items":{"type":"string","enum":list(ROLES)}}},"required":["roles"],"additionalProperties":False},
)


async def rpc(path, roles):
    reader, writer = await asyncio.open_unix_connection(path, limit=131072)
    try:
        writer.write((json.dumps(roles)+"\n").encode())
        await writer.drain()
        data = await reader.readline()
        if not data:
            raise ValueError("delegation ended")
        obj=json.loads(data)
        if not isinstance(obj,list) or [r["role"] for r in obj] != roles:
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
    from tasks.copy_trading.agent.contract import ROLE_TOOLS,role_registry
    from tasks.copy_trading.agent.runner import NS, PARENT_POLICY, delegated_specs, evidence_choices, tool_output
    from tasks.copy_trading.agent.prompts import case_observation, delegated_observation
    from tasks.copy_trading.agent.mcp_client import with_roles

    # All bindings have the same case and menu. The coordinator uses a
    # separate connection to an existing endpoint, not a specialist session.
    endpoint = "coin" if role == "parent" else role

    async def body(handles):
        schemas={r:delegated_specs(role_registry(r,h)) for r,h in handles.items()}
        if any(h.observation.get("run_binding")!=binding or h.observation.get("role")!=r for r,h in handles.items()):
            raise ValueError("invalid canonical role seal")
        if role=="inventory":
            print(json.dumps({"binding":binding,"parent_policy":PARENT_POLICY + case_observation(handles["coin"].observation["user"]),"roles":{
              r:{"system":h.observation["system"],"user":delegated_observation(r,h.observation["user"]),"tools":list(schemas[r].values())}
              for r,h in handles.items()}},allow_nan=False),flush=True)
            return
        server=Server("specialists" if role == "parent" else role)
        ledger={}
        @server.list_tools()
        async def tools():
            return ([PARENT_TOOL] if role == "parent" else []) + [types.Tool(name=n,description=s["description"],inputSchema=s["input_schema"]) for n,s in schemas[endpoint].items()]
        @server.call_tool()
        async def call(name,arguments):
            if role == "parent" and name == DELEGATE:
                reports = await rpc(socket, arguments["roles"])
                return [types.TextContent(type="text",text=json.dumps(reports,allow_nan=False))]
            if name not in schemas[endpoint]:
                raise ValueError("tool outside selected role")
            parts=await tool_output({"namespace":NS,"name":name,"arguments":json.dumps(arguments,allow_nan=False)},schemas[endpoint],handles[endpoint],delegated=True)
            if getattr(parts, "argument_rejected", False):
                # A correctable chart error has no observation or citation.
                return types.CallToolResult(isError=True, content=[
                    types.TextContent(type="text", text=part["text"]) for part in parts])
            if role != "parent":
                prior=len(ledger)
                parts=evidence_choices(name,parts,ledger)
                if len(ledger)==prior:
                    k="e"+str(len(ledger)+1)
                    ledger[k]={"tool":name,"field":"page_unavailable","value":True}
                    parts.append({"type":"input_text","text":"Evidence citations: "+json.dumps({k:ledger[k]})})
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
