"""Zero-model integration regression for a stalled prior evaluator process.

Run with the pinned Harbor Python and ordinary Docker access. A disposable
synthetic job is intentionally suspended after collection, then recovered.
It verifies the boundary fallback, not a reproduction of an unknown SDK race.
"""
import asyncio
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
from uuid import uuid4
from .job_session import start_mcp
from .persistent import restart_job_mcp


def main():
    fixture=Path(__file__).resolve().parent/"fixture"
    with tempfile.TemporaryDirectory(prefix="memebench-mcp-recovery-check-") as tmp:
        t=Path(tmp)
        env=dict(MEME_INPUT_MODE="synthetic",MEME_ROSTER_SHA256="",MEME_SEED="42",MEME_SIZE="2",
                 MEME_UID=str(os.getuid()),MEME_GID=str(os.getgid()),MEME_SHARED=str(fixture/"shared"),
                 MEME_EXAMPLES=str(fixture/"examples"),MEME_ROSTER=str(fixture/"examples"),
                 MEME_JOB_EVIDENCE=str(t/"evidence"),MEME_QUERY_ARTIFACTS="1",MEME_QUERY_ROOT=str(t/"query-files"))
        name="copy_trading_zeroshot-"+uuid4().hex[:12]
        with start_mcp(env,name,real=False):
            c=env["MEME_MCP_CONTAINER"]; evidence=t/"evidence"
            def run(*args):return subprocess.check_output(["docker",*args],text=True).strip()
            run("exec",c,"python","tasks/_harbor/serve.py","activate","1","case-001__probe")
            run("exec",c,"python","tasks/_harbor/serve.py","collect","case-001__probe")
            first=json.loads((evidence/"result.json").read_text());pid1=run("inspect","--format","{{.State.Pid}}",c)
            assert first["item"]==1 and first["status"]=="unanswered"
            run("kill","--signal=STOP",c)
            start=time.monotonic()
            asyncio.run(restart_job_mcp(c,evidence,"case-002__probe","injected_stalled_prior_worker"))
            pid2=run("inspect","--format","{{.State.Pid}}",c);assert pid2!=pid1
            run("exec",c,"python","tasks/_harbor/serve.py","activate","2","case-002__probe")
            assert json.loads((evidence/"active.json").read_text())=={"item":2,"trial":"case-002__probe"}
            assert json.loads((evidence/"receipts/case-001__probe/result.json").read_text())==first
            run("exec",c,"python","tasks/_harbor/serve.py","collect","case-002__probe")
            assert json.loads((evidence/"result.json").read_text())["item"]==2
            print("bounded recovery PASS; previous receipt retained, next case active",pid1,pid2,round(time.monotonic()-start,2),"seconds")
    print("disposable synthetic job cleaned; zero model calls")

if __name__=="__main__":main()
