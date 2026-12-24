"""Inside fresh Harbor Agent: use the exact existing harness and seal its vote."""
import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from tasks.copy_trading_zeroshot.agent.mcp_client import with_roles
from tasks.copy_trading_zeroshot.agent.contract import ROLE_TOOLS

ROOT=Path(__file__).resolve().parents[2]
ARMS={
 "simple-agent":("agent/run.sh",),
 "pi-agent-session":("adapter.mjs",),
 "codex-sdk":("agent/run.mjs",),
}
async def decision(name,args):
    async with streamable_http_client("http://mcp-server:8000/mcp") as (read,write,_):
        async with ClientSession(read,write) as session:
            await session.initialize()
            result=await session.call_tool(name,args)
            if result.isError:raise ValueError("Decision MCP call failed")
            return result.structuredContent["result"]

def binding(config):
    async def read(handles):
        return handles["coin"].observation["run_binding"]
    return with_roles(Path(config),tuple(ROLE_TOOLS),ROLE_TOOLS,read)

def run(harness):
    arm=ROOT/"benchmarks/copy_trading_zeroshot"/(harness+"+GPT-6-Luna-Medium")
    if harness not in ARMS:raise ValueError("Unknown harness")
    with tempfile.TemporaryDirectory(prefix="case-") as tmp:
        cfg=Path(tmp)/"mcp.json"
        cfg.write_text(json.dumps({"roles":{r:{"transport":"streamable-http","url":f"http://mcp-server:8000/{r}/mcp"} for r in ROLE_TOOLS}}))
        cfg.chmod(0o600)
        # Observation delivery starts only inside the native Agent phase.
        asyncio.run(decision("get_case",{}))
        job={"model":"gpt-6-luna","effort":"medium","harness":harness,
             "mcp_config":str(cfg),"case_timeout_seconds":300}
        env={k:v for k,v in os.environ.items() if k not in ("OPENAI_API_KEY","CODEX_API_KEY","STEP5_API_KEY","ANTHROPIC_API_KEY")}
        env.update(MEMEBENCH_HARBOR="1",MEMEBENCH_SIMPLE_AUTH="oauth",MEMEBENCH_PI_AUTH_MODE="oauth",MEMEBENCH_CODEX_AUTH="oauth")
        binary=arm/ARMS[harness][0]
        proc=subprocess.run([str(binary)],cwd=ROOT,input=json.dumps(job),text=True,capture_output=True,env=env)
        # Existing harness diagnostics are already redacted; retain only bounded
        # structural text via Harbor private logs.
        if proc.returncode!=0:
            raise RuntimeError("Adapter failed: "+proc.stderr[-1500:])
        parsed=json.loads(proc.stdout)
        if parsed.get("status","answered") not in ("answered","decided") or type(parsed.get("follow")) is not bool:
            raise RuntimeError("Adapter did not return a complete Boolean: "+str(parsed.get("status"))+" "+str(parsed.get("reason","")))
        if parsed.get("auth_mode")!="subscription_oauth" or not parsed.get("usage",{}).get("metered_requests",0):
            raise ValueError("Subscription inference usage receipt missing")
        result=asyncio.run(decision("submit_follow",{"follow":parsed["follow"]}))
        if result!={"accepted":True}:raise ValueError("MCP submission not sealed")
        # No prompt, private case, credentials or provider payload in output.
        print(json.dumps({"harness":harness,"follow":parsed["follow"],"auth_mode":parsed["auth_mode"],"usage":parsed["usage"]}))

if __name__=="__main__":
    if sys.argv[1]=="binding":print(binding(sys.argv[2]))
    else:run(sys.argv[1])
