"""Inside fresh Harbor Agent: use the exact existing harness and seal its vote."""
import asyncio
import json
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import shutil
import sys
import tempfile

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from tasks.copy_trading_zeroshot.agent.mcp_client import with_roles
from tasks.copy_trading_zeroshot.agent.contract import ROLE_TOOLS
from tasks._harbor.native_profile import native_supported,expected_auth_mode

ROOT=Path(__file__).resolve().parents[2]
NATIVE_TOOLS_PATH="/tmp/memebench-native-tools.jsonl"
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
    # Only one runtime login file is mounted; no datasets or host socket.
    if os.geteuid()==0:
        raise ValueError("Agent must be an ordinary non-root container user")
    status=Path("/proc/self/status").read_text()
    caps=next(x.split()[1] for x in status.splitlines() if x.startswith("CapEff:"))
    if int(caps,16)!=0:raise ValueError("Agent has unexpected capabilities")
    for private in ("/input","/workspace","/home/ubuntu","/var/run/docker.sock"):
        if Path(private).exists():raise ValueError("Unexpected private mount in Agent")
    if not Path("/query").is_dir() or not os.statvfs("/query").f_flag & os.ST_RDONLY:
        raise ValueError("Expected read-only per-trial query file mount")
    if verbose:print("Disposable non-root Docker Agent; read-only query files, runtime login only")

def prepare_auth(relative):
    # Make a private disposable copy before Harbor starts its timed phase:
    # the native SDK/CLI can update/refresh its normal store without mutating
    # the owner login, and nothing is copied into the image or result mounts.
    source=Path("/run/memebench/native-auth.json")
    relative=Path(relative)
    if relative.is_absolute() or ".." in relative.parts or not source.is_file():
        raise ValueError("Runtime native login file absent")
    target=Path("/home/agent")/relative
    target.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"wb") as dst,source.open("rb") as src:shutil.copyfileobj(src,dst)
    return target


def prepare_meter():
    # Agent-owned observation only; independent MCP/verifier owns decisions.
    fd=os.open("/tmp/memebench-provider.jsonl",os.O_WRONLY|os.O_CREAT|os.O_APPEND|os.O_NOFOLLOW,0o600)
    os.close(fd)


def run(harness):
    prompt_job=json.load(sys.stdin)
    text=prompt_job["task_instruction"]
    if sha256(text.encode("utf-8")).hexdigest()!=prompt_job["task_instruction_sha256"]:
        raise ValueError("Native task instruction digest mismatch")
    outer_check(verbose=False)
    # A fresh, private best-effort file is collected by Harbor even on timeout.
    # Only adapters append sanitized native tool events; no model reasoning.
    try:
        fd=os.open(NATIVE_TOOLS_PATH,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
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
        model=prompt_job["model"]
        if not native_supported(harness,model,prompt_job.get("effort")):
            raise ValueError("Unexpected native model+Harness")
        job={**prompt_job,"model":model,"effort":"medium","harness":harness,
             "mcp_config":str(cfg),"case_timeout_seconds":300}
        env={k:v for k,v in os.environ.items() if k not in ("OPENAI_API_KEY","CODEX_API_KEY","STEP5_API_KEY","ANTHROPIC_API_KEY")}
        mode="api-key" if model=="step-5" else "oauth"
        env.update(MEMEBENCH_HARBOR="1",MEMEBENCH_SIMPLE_AUTH=mode,MEMEBENCH_PI_AUTH_MODE=mode,MEMEBENCH_CODEX_AUTH=mode)
        binary=arm/ARMS[harness][0]
        proc=subprocess.run([str(binary)],cwd=ROOT,input=json.dumps(job),text=True,capture_output=True,env=env)
        # Existing harness diagnostics are already redacted; retain only bounded
        # structural text via Harbor private logs.
        try:parsed=json.loads(proc.stdout)
        except (ValueError,TypeError):parsed={}
        if not isinstance(parsed,dict):parsed={}
        from tasks._harbor.provider_block import observed_block,verify_meter,METER
        if observed_block():
            if (parsed.get("reason")!="provider_blocked" or parsed.get("status")!="error" or parsed.get("follow") is not None
                    or parsed.get("auth_mode")!=expected_auth_mode(model) or parsed.get("task_instruction_sha256")!=prompt_job["task_instruction_sha256"]):
                raise RuntimeError("Ambiguous explicit provider block; no accepted decision")
            proof=verify_meter(METER,harness,model)
            # Preserve true unanswered status: never invoke submit_follow(false).
            # Harbor's verifier observes the unchanged unanswered MCP receipt.
            print(json.dumps({"harness":harness,"status":"no_answer","follow":None,"reason":"provider_blocked",
                              "auth_mode":parsed["auth_mode"],"usage":parsed.get("usage") or {},"provider_block":proof,
                              "task_instruction_sha256":parsed["task_instruction_sha256"]}))
            return
        if proc.returncode!=0 or parsed.get("status","answered") not in ("answered","decided") or type(parsed.get("follow")) is not bool:
            from tasks._harbor.outcome import classify
            disposition,reason,details=classify(parsed,proc.stderr,proc.returncode,expected_auth_mode(model)) if model=="step-5" else classify(parsed,proc.stderr,proc.returncode)
            if disposition=="infrastructure":
                raise RuntimeError("Adapter infrastructure: "+json.dumps({"reason":reason,"diagnostics":details}))
            # This is NOT a submitted false Boolean. The evaluator scores a
            # consumed no-answer attempt as no trade and preserves its reason.
            print(json.dumps({"harness":harness,"status":"no_answer","follow":None,"reason":reason,
                 "auth_mode":parsed["auth_mode"],"usage":parsed.get("usage",{}),"diagnostics":details}))
            return
        if parsed.get("task_instruction_sha256")!=prompt_job["task_instruction_sha256"]:
            raise ValueError("Adapter first task block digest mismatch")
        if parsed.get("auth_mode")!=expected_auth_mode(model) or not parsed.get("usage",{}).get("metered_requests",0):
            raise ValueError("Native inference authentication or usage receipt missing")
        from tasks._harbor.session_log import SessionLog
        session_log=None
        try:session_log=SessionLog()
        except (OSError,ValueError):pass
        harness_ended=session_log is not None and session_log.prior_event=="harness_end"
        if session_log:session_log.append("tool_call",agent="participant",id="submit_follow",name="submit_follow",args={"follow":parsed["follow"]})
        try:
            result=asyncio.run(decision("submit_follow",{"follow":parsed["follow"]}))
            if result!={"accepted":True}:raise ValueError("MCP submission not sealed")
        except Exception as error:
            if session_log:
                session_log.append("tool_error",agent="participant",id="submit_follow",kind=type(error).__name__)
                session_log.close("failed",event="session_end")
            raise
        if session_log:
            session_log.append("tool_result",agent="participant",id="submit_follow",name="submit_follow",result=result)
            session_capture=session_log.close("complete",event="session_end")
            session_capture["complete"]=session_capture["complete"] and harness_ended
        else:session_capture={"events":0,"complete":False}
        # No prompt, private case, credentials or provider payload in output.
        counts=parsed.get("native_events",{})
        allowed={"read","bash","write","edit","compaction_start","compaction_completed","command_execution","file_change"}
        counts={k:v for k,v in counts.items() if k in allowed and type(v) is int and v>=0} if isinstance(counts,dict) else {}
        if harness=="simple-agent":
            counts["local_shell"]=sum(line=="MEME_NATIVE_TOOL local_shell" for line in proc.stderr.splitlines())
            if type(parsed["usage"].get("context_compactions")) is int:
                counts["compaction_completed"]=parsed["usage"]["context_compactions"]
        print(json.dumps({"harness":harness,"follow":parsed["follow"],"auth_mode":parsed["auth_mode"],"usage":parsed["usage"],"native_events":counts,
                         "task_instruction_version":prompt_job["task_instruction_version"],"task_instruction_sha256":parsed["task_instruction_sha256"],"session_log":session_capture}))

if __name__=="__main__":
    if sys.argv[1]=="binding":print(binding(sys.argv[2]))
    elif sys.argv[1]=="outer-check":outer_check()
    elif sys.argv[1]=="prepare-auth":
        outer_check();prepare_auth(sys.argv[2]);prepare_meter()
    else:run(sys.argv[1])
