"""Harbor 0.15 Docker environment using one evaluator service per ZeroShot job."""
import asyncio
import contextlib
import json
import re
import os
from pathlib import Path
import subprocess
import shutil
import time
from datetime import datetime,timezone

from harbor.environments.docker.docker import DockerEnvironment
from harbor.environments.base import ExecResult

def pending_query_events(path):
    """Only trusted sidecar events, never model text or query result data."""
    if not path.is_file():return set()
    dispatched=set(); finished=set(); cancelled=set()
    for line in path.read_text().splitlines():
        row=json.loads(line); request=row.get("request")
        if row.get("event")=="dispatch":dispatched.add(request)
        elif row.get("event") in ("completed","failed"):finished.add(request)
        elif row.get("event")=="cancelled":cancelled.add(request)
    return (dispatched-finished)|cancelled


async def restart_job_mcp(container, evidence, trial, reason):
    """Recover a stuck prior server ONLY outside the timed Agent phase."""
    shared=os.getenv("MEME_MCP_LANE")
    if not shared and not re.fullmatch(r"copy_trading_zeroshot-[a-f0-9]{12}-mcp",container):
        raise ValueError("Not the job-owned MCP container")
    evidence=Path(evidence)
    def log(event):
        with (evidence/"lifecycle.jsonl").open("a") as f:
            f.write(json.dumps({"event":event,"trial":trial,"reason":reason,"at":datetime.now(timezone.utc).isoformat()})+"\n")
    log("restart_start")
    # Preserve any failed activation receipt before restarting a stale worker.
    failed=evidence/"activation-error.json"
    if failed.exists():failed.rename(evidence/f"activation-error-{time.time_ns()}.json")
    if shared:
        from tasks._harbor.job_session import stop_lane,launch_lane,wait_lane
        await asyncio.to_thread(stop_lane,container,shared)
        await asyncio.to_thread(launch_lane,container,shared)
        await asyncio.to_thread(wait_lane,container,os.environ["MEME_MCP_LANE_IP"])
        log("restart_ready")
        return
    proc=await asyncio.create_subprocess_exec("docker","restart","--time","1",container,stdout=asyncio.subprocess.DEVNULL,stderr=asyncio.subprocess.PIPE)
    _,err=await asyncio.wait_for(proc.communicate(),timeout=30)
    if proc.returncode:raise RuntimeError("Could not restart job-owned MCP: "+err.decode(errors="replace")[-180:])
    deadline=time.monotonic()+120
    while time.monotonic()<deadline:
        health=await asyncio.create_subprocess_exec("docker","exec",container,"python","-c",
            "import urllib.request; urllib.request.urlopen('http://localhost:8000/health',timeout=2)",stdout=asyncio.subprocess.DEVNULL,stderr=asyncio.subprocess.DEVNULL)
        if await health.wait()==0:
            log("restart_ready")
            return
        await asyncio.sleep(.5)
    raise RuntimeError("Recovered job-owned MCP not healthy")


class PersistentMCP(DockerEnvironment):
    """Harbor still starts/stops every Agent and runs its native verifier.
    Only the job-owned MCP sidecar persists between trials.
    """
    async def _run_docker_compose_command(self, command, check=True, timeout_sec=None, on_output=None):
        # All participant/verifier artifacts are collected before teardown.
        # A dead shell/idle PID must not add a ten-second grace per question.
        if command and command[0] in ("stop","down"):
            command=[*command,"--timeout","1"]
        return await super()._run_docker_compose_command(command,check=check,timeout_sec=timeout_sec,on_output=on_output)

    async def start(self, force_build: bool):
        if "__verifier__" not in self.session_id and os.getenv("MEME_AUTH_FILE"):
            free=shutil.disk_usage(os.environ["MEME_JOB_EVIDENCE"]).free
            if free<5*1024**3:raise RuntimeError("Root disk below 5 GiB; new trial paused")
        await super().start(force_build)
        # A separate verifier environment must not activate/change the case.
        if "__verifier__" in self.session_id:
            # Harbor builds normally embed tests in a new verifier image and
            # skip test upload. With our existing prebuilt image, copy only
            # this trial's trusted verifier scripts after participant teardown.
            await self.ensure_dirs(["/tests"])
            await self.upload_dir(self.environment_dir,"/tests")
            return
        if os.getenv("MEME_TASK_MODE")=="copy_trading_modeling":
            return  # its native session lives until the entire trial ends
        match=re.match(r"^case-(\d+)__",self.session_id)
        if not match:raise RuntimeError("Expected native ZeroShot case trial ID")
        ordinal=int(match.group(1))
        evidence=Path(os.environ["MEME_JOB_EVIDENCE"])
        marker=evidence/"restart-required.json"
        recovered=False
        if marker.exists():
            await restart_job_mcp(os.environ["MEME_MCP_CONTAINER"],evidence,self.session_id,"previous_query_not_finished")
            marker.unlink()
            recovered=True
        activate="python tasks/_harbor/serve.py activate "+str(ordinal)+" "+self.session_id
        try:
            await self._exec_mcp(activate,timeout_sec=80)
        except (RuntimeError,asyncio.TimeoutError):
            if recovered:raise
            await restart_job_mcp(os.environ["MEME_MCP_CONTAINER"],evidence,self.session_id,"activation_failed")
            await self._exec_mcp(activate,timeout_sec=80)

    async def _exec_mcp(self, command, *, timeout_sec=60):
        if lane:=os.getenv("MEME_MCP_LANE"):
            from tasks._harbor.job_session import shared_lane_command
            command=shared_lane_command(lane,command)
        p=await asyncio.create_subprocess_exec("docker","exec",os.environ["MEME_MCP_CONTAINER"],
              "sh","-c",command,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE)
        try:out,err=await asyncio.wait_for(p.communicate(),timeout=timeout_sec)
        except asyncio.TimeoutError:
            p.kill();await p.wait();raise
        if p.returncode:
            raise RuntimeError("Persistent MCP command failed: "+err.decode(errors="replace")[-400:])
        return ExecResult(stdout=out.decode(),stderr=err.decode(),return_code=0)

    async def service_exec(self, command, *, service=None, cwd=None, env=None, timeout_sec=None, user=None):
        if service=="mcp-server":
            if command=="python tasks/_harbor/serve.py collect":
                modeling=os.getenv("MEME_TASK_MODE")=="copy_trading_modeling"
                if not modeling:command+=" "+self.session_id
                result=await self._exec_mcp(command,timeout_sec=timeout_sec or 60)
                self._collected_active_trial=True
                # Agent has stopped; only query counts/hashes remain. Do not
                # accumulate raw pages across 200 disposable trials.
                if not modeling and os.getenv("MEME_QUERY_ARTIFACTS")=="1":
                    evidence=Path(os.environ["MEME_JOB_EVIDENCE"])
                    pending=pending_query_events(evidence/"query-events.jsonl")
                    if pending:
                        (evidence/"restart-required.json").write_text(json.dumps({"trial":self.session_id,"pending_query_count":len(pending)}))
                    case=self.session_id.split("__",1)[0]
                    shutil.rmtree(Path(os.environ["MEME_QUERY_ROOT"])/case,ignore_errors=True)
                return result
            return await self._exec_mcp(command,timeout_sec=timeout_sec or 60)
        return await super().service_exec(command,service=service,cwd=cwd,env=env,timeout_sec=timeout_sec,user=user)

    async def service_download_file(self, source_path, target_path, *, service=None):
        if service!="mcp-server":
            return await super().service_download_file(source_path,target_path,service=service)
        if not getattr(self,"_collected_active_trial",False):
            raise RuntimeError("No matching active MCP trial collected; refuse stale evidence")
        target=Path(target_path)
        target.parent.mkdir(parents=True,exist_ok=True)
        if lane:=os.getenv("MEME_MCP_LANE"):
            if not source_path.startswith("/evidence/"):raise ValueError("Unknown shared-lane artifact")
            source_path=str(Path(lane).parent/source_path.removeprefix("/evidence/"))
        p=await asyncio.create_subprocess_exec("docker","cp",os.environ["MEME_MCP_CONTAINER"]+":"+source_path,str(target),
             stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE)
        _,err=await p.communicate()
        if p.returncode:
            raise RuntimeError("Persistent MCP artifact copy failed: "+err.decode(errors="replace")[-400:])

