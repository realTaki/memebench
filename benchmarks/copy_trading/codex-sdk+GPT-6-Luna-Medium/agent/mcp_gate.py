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
    description="Run all three bound specialists (Coin, Wallet, Timing) concurrently exactly once and return their sealed reports.",
    inputSchema={"type":"object","properties":{},"additionalProperties":False},
)


async def rpc(path):
    reader, writer = await asyncio.open_unix_connection(path, limit=131072)
    try:
        writer.write(b"delegate\n")
        await writer.drain()
        data = await reader.readline()
        if not data:
            raise ValueError("delegation ended")
        obj=json.loads(data)
        if not isinstance(obj,list) or len(obj)!=3:
            raise ValueError("three reports unavailable")
        return obj
    finally:
        writer.close()
        await writer.wait_closed()


async def run(server):
    async with stdio_server() as (reader,writer):
        await server.run(reader,writer,server.create_initialization_options())


async def parent(path):
    server=Server("specialists")
    @server.list_tools()
    async def tools():
        return [PARENT_TOOL]
    @server.call_tool()
    async def call(name,arguments):
        if name!=DELEGATE or arguments:
            raise ValueError("wrong delegation")
        return [types.TextContent(type="text",text=json.dumps(await rpc(path),allow_nan=False))]
    await run(server)


def bound(role,cfg,binding):
    # Public task endpoints are Python modules launched from the repository root.
    import os
    os.chdir(Path(__file__).resolve().parents[4])
    from tasks.copy_trading.agent.contract import ROLE_TOOLS,role_registry
    from tasks.copy_trading.agent.runner import NS, PARENT_POLICY, delegated_specs, evidence_choices, tool_output
    from tasks.copy_trading.agent.prompts import delegated_observation
    from tasks.copy_trading.agent.mcp_client import with_roles

    async def body(handles):
        schemas={r:delegated_specs(role_registry(r,h)) for r,h in handles.items()}
        if any(h.observation.get("run_binding")!=binding or h.observation.get("role")!=r for r,h in handles.items()):
            raise ValueError("invalid canonical role seal")
        if role=="inventory":
            print(json.dumps({"binding":binding,"parent_policy":PARENT_POLICY,"roles":{
              r:{"system":h.observation["system"],"user":delegated_observation(r,h.observation["user"]),"tools":list(schemas[r].values())}
              for r,h in handles.items()}},allow_nan=False),flush=True)
            return
        server=Server(role)
        ledger={}
        @server.list_tools()
        async def tools():
            return [types.Tool(name=n,description=s["description"],inputSchema=s["input_schema"]) for n,s in schemas[role].items()]
        @server.call_tool()
        async def call(name,arguments):
            if name not in schemas[role]:
                raise ValueError("tool outside selected role")
            parts=await tool_output({"namespace":NS,"name":name,"arguments":json.dumps(arguments,allow_nan=False)},schemas[role],handles[role],delegated=True)
            if getattr(parts, "argument_rejected", False):
                # A correctable chart error has no observation or citation.
                return types.CallToolResult(isError=True, content=[
                    types.TextContent(type="text", text=part["text"]) for part in parts])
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
    with_roles(Path(cfg),ROLES if role=="inventory" else (role,),ROLE_TOOLS,body)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("role",choices=(*ROLES,"parent","inventory"))
    p.add_argument("config_or_socket")
    p.add_argument("binding",nargs="?")
    a=p.parse_args()
    if a.role=="parent":
        asyncio.run(parent(a.config_or_socket))
    else:
        if not a.binding:
            p.error("explicit binding required")
        bound(a.role,a.config_or_socket,a.binding)
