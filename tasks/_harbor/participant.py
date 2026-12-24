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

def outer_check(*, verbose=True):
    # A real, unprivileged Docker environment is the Codex shell sandbox.
    # The model cannot read owner OAuth, datasets, host paths or Docker socket.
    if os.geteuid()==0:
        raise ValueError("Agent must be an ordinary non-root container user")
    status=Path("/proc/self/status").read_text()
    caps=next(x.split()[1] for x in status.splitlines() if x.startswith("CapEff:"))
    if int(caps,16)!=0:raise ValueError("Agent has unexpected capabilities")
    for private in ("/input","/workspace","/home/ubuntu","/var/run/docker.sock",
                    "/run/memebench/codex-auth.json","/run/memebench/provider-auth.json","/home/agent/.codex/auth.json","/home/agent/.pi/agent/auth.json"):
        if Path(private).exists():raise ValueError("Unexpected private mount in Codex Agent")
    routes=Path("/proc/net/route").read_text().splitlines()[1:]
    if any(row.split()[1]=="00000000" for row in routes if len(row.split())>1):
        raise ValueError("Unexpected external default route")
    if Path("/proc/net/ipv6_route").is_file():
        for row in Path("/proc/net/ipv6_route").read_text().splitlines():
            parts=row.split()
            if parts and parts[0]=="0"*32 and parts[1]=="00" and parts[-1]!="lo":
                raise ValueError("Unexpected IPv6 default route")
    if not Path("/query").is_dir() or not os.statvfs("/query").f_flag & os.ST_RDONLY:
        raise ValueError("Expected read-only per-trial query file mount")
    if verbose:print("Disposable non-root Docker Agent; read-only query files only; no private credential/data mounts or default route")

def run(harness):
    outer_check(verbose=False)
    # A fresh, private best-effort file is collected by Harbor even on timeout.
    # Only adapters append sanitized native tool events; no model reasoning.
    try:
        fd=os.open("/tmp/memebench-native-tools.jsonl",os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        os.close(fd)
    except OSError:pass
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
        try:parsed=json.loads(proc.stdout)
        except (ValueError,TypeError):parsed={}
        if not isinstance(parsed,dict):parsed={}
        if proc.returncode!=0 or parsed.get("status","answered") not in ("answered","decided") or type(parsed.get("follow")) is not bool:
            from tasks._harbor.outcome import classify
            disposition,reason,details=classify(parsed,proc.stderr,proc.returncode)
            if disposition=="infrastructure":
                raise RuntimeError("Adapter infrastructure: "+json.dumps({"reason":reason,"diagnostics":details}))
            # This is NOT a submitted false Boolean. The evaluator scores a
            # consumed no-answer attempt as no trade and preserves its reason.
            print(json.dumps({"harness":harness,"status":"no_answer","follow":None,"reason":reason,
                 "auth_mode":parsed["auth_mode"],"usage":parsed.get("usage",{}),"diagnostics":details}))
            return
        if parsed.get("auth_mode")!="subscription_oauth" or not parsed.get("usage",{}).get("metered_requests",0):
            raise ValueError("Subscription inference usage receipt missing")
        result=asyncio.run(decision("submit_follow",{"follow":parsed["follow"]}))
        if result!={"accepted":True}:raise ValueError("MCP submission not sealed")
        # No prompt, private case, credentials or provider payload in output.
        counts=parsed.get("native_events",{})
        allowed={"read","bash","write","edit","compaction_start","compaction_completed","command_execution","file_change"}
        counts={k:v for k,v in counts.items() if k in allowed and type(v) is int and v>=0} if isinstance(counts,dict) else {}
        if harness=="simple-agent":counts["local_shell"]=sum(line=="MEME_NATIVE_TOOL local_shell" for line in proc.stderr.splitlines())
        print(json.dumps({"harness":harness,"follow":parsed["follow"],"auth_mode":parsed["auth_mode"],"usage":parsed["usage"],"native_events":counts}))

if __name__=="__main__":
    if sys.argv[1]=="binding":print(binding(sys.argv[2]))
    elif sys.argv[1]=="outer-check":outer_check()
    else:run(sys.argv[1])
