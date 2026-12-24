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

from harbor.environments.docker.docker import DockerEnvironment
from harbor.environments.base import ExecResult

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
        match=re.match(r"^case-(\d+)__",self.session_id)
        if not match:raise RuntimeError("Expected native ZeroShot case trial ID")
        ordinal=int(match.group(1))
        await self._exec_mcp("python tasks/_harbor/serve.py activate "+str(ordinal)+" "+self.session_id, timeout_sec=80)

    async def _exec_mcp(self, command, *, timeout_sec=60):
        p=await asyncio.create_subprocess_exec("docker","exec",os.environ["MEME_MCP_CONTAINER"],
              "sh","-c",command,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE)
        out,err=await asyncio.wait_for(p.communicate(),timeout=timeout_sec)
        if p.returncode:
            raise RuntimeError("Persistent MCP command failed: "+err.decode(errors="replace")[-400:])
        return ExecResult(stdout=out.decode(),stderr=err.decode(),return_code=0)

    async def service_exec(self, command, *, service=None, cwd=None, env=None, timeout_sec=None, user=None):
        if service=="mcp-server":
            if command=="python tasks/_harbor/serve.py collect":
                command+=" "+self.session_id
                result=await self._exec_mcp(command,timeout_sec=timeout_sec or 60)
                self._collected_active_trial=True
                # Agent has stopped; only query counts/hashes remain. Do not
                # accumulate raw pages across 200 disposable trials.
                if os.getenv("MEME_QUERY_ARTIFACTS")=="1":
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
        p=await asyncio.create_subprocess_exec("docker","cp",os.environ["MEME_MCP_CONTAINER"]+":"+source_path,str(target),
             stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE)
        _,err=await p.communicate()
        if p.returncode:
            raise RuntimeError("Persistent MCP artifact copy failed: "+err.decode(errors="replace")[-400:])

