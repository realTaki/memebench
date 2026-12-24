"""One offline SDK run across actual Linux participant isolation, supervision and sealed scoring.
Operator acceptance only. The participants, data, scoring token and P&L are synthetic.
Use the SDK environment documented next to this file on a Linux host with bubblewrap
and permitted user namespaces. In an empty environment, set BENCHMARK_MODE=TESTING,
PYTHON_DOTENV_DISABLED=1, HOME to an empty mode-0700 directory, and a minimal PATH.
Invoke its pinned Python -I -B with this script, --expected-commit <reviewed Git SHA>
and --output-dir <new path beneath an owner-only directory>. No hosted job is created.

One official Task.run owns one fixed Session and ledger. The two MCP tool calls of
each phase enclose a real namespace/watchdog exchange. The isolated scorer reads
the frozen decision stream only after all 201 stage workers have drained, and its
synthetic result must match the trusted SDK task's reference replay. Integration
uses the public-signal bridge provided here, not a provider/model transport.
"""
import argparse
import asyncio
from contextlib import ExitStack
from dataclasses import asdict
from hashlib import sha256
import importlib.metadata
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys

KIT = Path(__file__).resolve().parent
ROOT = KIT.parents[1]
STUB = "synthetic-integration-only"

PARTICIPANT = """import json,os,sys
from pathlib import Path
req=json.loads(sys.stdin.readline())
assert set(req)=={'phase','public','nonce'}
assert os.getpid()==1 and os.getcwd()=='/work' and not Path('/scorer').exists() and not Path('/proc/self/status').exists()
assert not Path('/workspace').exists() and set(os.environ) <= {'LC_CTYPE','LC_ALL','PWD','PATH'}
assert os.environ.get('PWD','/work') == '/work'
if req['phase']=='fit':
    assert req['public']['supervised_labels'] is False and len(req['public']['rows'])==1
    answer={'state':{'public_policy':'even-ordinal'}}
else:
    packet=req['public']
    assert packet['state']=={'public_policy':'even-ordinal'}
    assert set(packet['signal'])=={'ordinal','signal_time','signal_block','token_address','wallet_address'}
    i=packet['signal']['ordinal']
    answer={'ordinal':i,'follow':i%2==0}
print(json.dumps({'answer':answer,'nonce':req['nonce'],'scorer_visible':False}))
"""
SCORER = """import json,sys,os,hashlib
from pathlib import Path
base=Path('/scorer')
assert os.getpid()==1 and os.getcwd()=='/work' and not Path('/workspace').exists() and not Path('/proc/self/status').exists()
assert {f.name for f in base.iterdir()}=={'labels','score_credential','score_artifact','decisions'}
raw=(base/'decisions').read_bytes();cases=[json.loads(x) for x in raw.splitlines()]
labels=json.loads((base/'labels').read_bytes())
assert len(cases)==len(labels)==200 and {c['sample_id'] for c in cases}==set(labels)
assert (base/'score_credential').read_text()=='synthetic-integration-only'
policy=json.loads((base/'score_artifact').read_text())
assert policy['rule']=='synthetic-net-if-follow' and set(policy)=={'rule','nonce'}
print(json.dumps({'decision_sha256':hashlib.sha256(raw).hexdigest(),'N':len(cases),
                  'synthetic_pnl':sum(labels[row['sample_id']] for row in cases if row['follow']),
                  'mount_count':len(list(base.iterdir())),'nonce':policy['nonce']}))
"""


def write(path, data):
    with path.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())


def encode(data):
    return (json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n").encode()


def validate_sources(commit):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(ROOT), *args])
    names = git("ls-tree", "-r", "--name-only", commit, "tasks/copy_trading_modeling",
                "tasks/copy_trading_zeroshot", "tasks/download_datasets.py", "kaggle-kit/compatibility/synthetic_cases.py",
                "kaggle-kit/compatibility/official_v063_mocks.py").decode().splitlines()
    selected = [n for n in names if n.endswith(".py")]
    for required in ("tasks/copy_trading_modeling/hosted_isolation.py", "tasks/copy_trading_modeling/watchdog.py",
                     "kaggle-kit/compatibility/synthetic_cases.py", "tasks/copy_trading_modeling/hosted_task.py"):
        if required not in selected:
            raise ValueError("integration component not in the given source revision: "+required)
    for n in selected:
        if (ROOT/n).read_bytes() != git("show", commit+":"+n):
            raise ValueError("formal checkout does not match the source pin: "+n)
    return {n: sha256((ROOT/n).read_bytes()).hexdigest() for n in selected}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-commit", required=True)
    parser.add_argument("--output-dir", type=Path, required=True, help="a fresh path in an existing owner-private directory")
    args = parser.parse_args()
    if not sys.flags.isolated or not sys.flags.dont_write_bytecode or not __debug__:
        raise ValueError("use the locked SDK Python -I -B with assertions enabled")
    if not (os.environ.get("BENCHMARK_MODE")=="TESTING" and os.environ.get("PYTHON_DOTENV_DISABLED")=="1"
            and not os.environ.keys()-{"HOME","PATH","BENCHMARK_MODE","PYTHON_DOTENV_DISABLED","TZ","LC_CTYPE"}):
        raise ValueError("use an empty environment with a fresh HOME, SDK TESTING, and dotenv disabled")
    out=args.output_dir
    if (not re.fullmatch(r"[0-9a-f]{40}", args.expected_commit) or not out.is_absolute()
            or out.parent.resolve(strict=True)!=out.parent or out.exists() or out.is_symlink()
            or out.parent.stat().st_uid!=os.geteuid() or out.parent.stat().st_mode & 0o077):
        raise ValueError("invalid release pin or owner-private output destination")
    home=Path(os.environ["HOME"])
    if (home.resolve(strict=True)!=home or home.stat().st_uid!=os.geteuid() or home.stat().st_mode & 0o077
            or not home.is_dir() or any(home.iterdir())):
        raise ValueError("HOME must be an empty private fixture directory")
    os.umask(0o077)
    checked=validate_sources(args.expected_commit)
    out.mkdir(mode=0o700)
    sys.path[:0]=[str(ROOT),str(KIT)]
    blocked=[]
    def offline(event, args):
        if (event in {"socket.connect","socket.sendto","socket.getaddrinfo","socket.gethostbyname","socket.gethostbyaddr"}
            or (event=="socket.__new__" and args[1]!=socket.AF_UNIX)):
            frame=sys._getframe(1)
            is_ipv6_probe=(event=="socket.__new__" and args[1]==socket.AF_INET6
                           and frame.f_back is not None and frame.f_back.f_globals.get("__name__")=="urllib3.util.connection")
            blocked.append("local-ipv6-probe" if is_ipv6_probe else event)
            raise PermissionError("offline acceptance")
    sys.addaudithook(offline)
    import kaggle_benchmarks as kbench
    from kaggle_benchmarks import contexts
    from kaggle_benchmarks.clients import InMemoryClient
    from kaggle_benchmarks.kaggle.client import KaggleClient
    from mcp.shared.memory import create_connected_server_and_client_session
    from official_v063_mocks import MockedChat
    from synthetic_cases import FakeEvaluation, fixture
    from tasks.copy_trading_modeling.hosted_receipt import RAW_COMPLETED,audit,private_json
    from tasks.copy_trading_modeling.hosted_task import PrivateHost,kaggle_ci_parent,make_kaggle_task
    from tasks.copy_trading_modeling.hosted_isolation import ApprovedScript,LinuxScorerBoundary,ScorerFiles
    from tasks.copy_trading_modeling.intake import COUNT,LIVE_NS,Rejected
    from tasks.copy_trading_modeling.session import Session

    assert kbench.__version__==importlib.metadata.version("kaggle_benchmarks")=="0.6.3"
    assert type(kbench.client) is InMemoryClient and not kbench.llms and not kbench.config.enable_caching
    roster_doc,raw_roster,roster,history=fixture()
    write(out/"roster.json",raw_roster)
    nonce=os.urandom(16).hex()
    def pinned(name,code):
        p=out/name
        write(p,code.encode())
        return ApprovedScript(p,sha256(code.encode()).hexdigest())
    participant=pinned("synthetic_participant.py",PARTICIPANT)
    scorer=pinned("synthetic_scorer.py",SCORER)
    protected=ScorerFiles(out/"labels.json",out/"synthetic-role.txt",out/"score-artifact.json")
    write(protected.labels,encode({b.sample_id.hex():1 for b in roster.bindings}))
    write(protected.score_credential,STUB.encode());write(protected.score_artifact,encode({"rule":"synthetic-net-if-follow","nonce":nonce}))
    parents=[]; stages=[]; sessions=[]; boundaries=[]; score_results=[];shared_deadlines=set()
    model=MockedChat.from_contents(["in-memory fit","in-memory live"])
    class RosterEvaluation(FakeEvaluation):
        def read_row_group(self,group,columns):
            assert len(score_results)==1, "reference simulation called before the isolated scorer gate"
            return super().read_row_group(group,columns)
    evaluation=RosterEvaluation(roster)
    def parent():
        p=kaggle_ci_parent(contexts.get_current());parents.append(p);return p
    def open_session():
        assert len(parents)==1 and not sessions
        s=Session(roster,history,evaluation,out/"session")
        sessions.append(s)
        interpreter=Path("/usr/bin/python3").resolve(strict=True)
        matches=re.fullmatch(r"python(3)\.(\d+)", interpreter.name)
        assert matches, "use the distribution Python supported by the pinned isolation module"
        boundary=LinuxScorerBoundary(s,participant,scorer,protected,
                                     python_version=tuple(map(int,matches.groups())))
        boundaries.append(boundary)
        try: boundary.launch_scorer()
        except Rejected: pass
        else: raise AssertionError("scorer accepted before the first participant")
        return s
    def sandbox_call(boundary,packet):
        # Each fixed synthetic frame is below PIPE_BUF; no unconsumed-reader deadlock.
        with ExitStack() as stack:
            ri,wi=os.pipe();ro,wo=os.pipe()
            for fd in (ri,wi,ro,wo):stack.callback(os.close,fd)
            data=encode(packet)
            assert len(data)<=os.fpathconf(wi,"PC_PIPE_BUF") and os.write(wi,data)==len(data)
            receipt=boundary.supervise_participant(stdin_fd=ri,stdout_fd=wo)
            # The admitted worker is PID 1 of a new private namespace. The outer
            # subreaper certifies exactly one cleanly reaped direct child and ECHILD.
            assert receipt.exit_code==0 and receipt.killed==0 and receipt.nonzero_descendants==0
            assert (receipt.status,receipt.reaped) == ("finished",1)
            os.set_blocking(ro,False)
            response=os.read(ro,4096)
            assert 0<len(response)<4096 and response.endswith(b"\n")
            msg=json.loads(response)
            assert set(msg)=={"answer","nonce","scorer_visible"} and msg["nonce"]==nonce and msg["scorer_visible"] is False
            return receipt,msg["answer"]
    async def transact(server,phase,ordinal,deadline):
        boundary=boundaries[0]
        async with create_connected_server_and_client_session(server) as client:
            names={t.name for t in (await client.list_tools()).tools}
            async def call(name,params):
                result=await client.call_tool(name,params)
                assert not result.isError and result.structuredContent.keys()=={"result"}
                return result.structuredContent["result"]
            assert evaluation.score_reads==0
            if phase=="fit":
                assert ordinal is None and not stages and names=={"fit_history","seal_fit"}
                public=await call("fit_history",{"offset":0}); assert model.prompt("Synthetic fit fixture.")=="in-memory fit"
            else:
                assert ordinal==len(stages) and names=={"current_signal","submit_follow"}
                public=await call("current_signal",{}); shared_deadlines.add(deadline())
                if ordinal==1:assert model.prompt("Synthetic live fixture.")=="in-memory live"
            budget=deadline();assert budget is not None
            receipt,ans=sandbox_call(boundary,{"phase":phase,"public":public,"nonce":nonce})
            assert receipt.observed_ns<=receipt.drained_ns<budget
            result=await call("seal_fit" if phase=="fit" else "submit_follow",ans)
            assert result==({"sealed":True} if phase=="fit" else {"accepted":True})
            stages.append(dict(parent=parents[0],phase=phase,ordinal=ordinal,deadline_ns=budget,
                               participant_scorer_visible=False,**asdict(receipt)))
            if ordinal==COUNT:
                process=boundary.launch_scorer()
                try: data,error=process.communicate(timeout=8)
                except BaseException:
                    process.kill();process.wait();raise
                assert process.returncode==0 and not error and len(data)<=4096
                returned=json.loads(data)
                assert returned=={"decision_sha256":sha256((out/"session/decisions.jsonl").read_bytes()).hexdigest(),
                                  "N":COUNT,"synthetic_pnl":100,"mount_count":4,"nonce":nonce}
                score_results.append(returned)
    def drive(llm,server,phase,ordinal,deadline):
        assert llm is model and len(sessions)==len(boundaries)==1
        try:
            asyncio.run(transact(server,phase,ordinal,deadline))
        except BaseException as exc:
            # Keep the original SDK error; this record is never a completed integration receipt.
            if not (out/"failed-stage.json").exists():
                write(out/"failed-stage.json",encode(dict(phase=phase,ordinal=ordinal,completed=len(stages),
                                                        exception=type(exc).__name__)))
            raise
    task=make_kaggle_task(kbench,PrivateHost(parent,open_session,drive),retain_private_raw=True)
    assert kbench.client.registry=={"copy-trading-v2":task}
    run=task.run(model)
    assert len(stages)==COUNT+1 and len(parents)==len(score_results)==len(shared_deadlines)==1
    assert not run.subruns and run.result==score_results[0]["synthetic_pnl"] and len(model.invocations)==2 and evaluation.score_reads==1
    KaggleClient(out,use_cache=False).store_run(run)
    raw_path,=list(out.glob("*.run.json"))
    raw,raw_digest=private_json(raw_path,32<<20)
    ledger,ledger_digest=private_json(out/"session/hosted-evidence.json",512<<10)
    assert parents[0]=={"field":"pyRunId","value":raw["pyRunId"]} and raw["state"]==RAW_COMPLETED
    assert ledger["live_deadline_ns"]-ledger["live_start_ns"]==LIVE_NS and shared_deadlines=={ledger["live_deadline_ns"]}
    verified=audit(raw,ledger,roster_doc,roster.commitment)
    assert verified["accepted"]==COUNT and verified["complete_ledger"] and verified["single_parent_reconciled"]
    rows=ledger["cases"];assert all(s["parent"]==r["parent_run"] and s["ordinal"]==r["ordinal"] and
                    r["issued_ns"]<=s["observed_ns"]<=s["drained_ns"]<=r["durable_ns"] for s,r in zip(stages[1:],rows,strict=True))
    assert len(blocked)<=1 and all(x=="local-ipv6-probe" for x in blocked)
    recorded=b"".join(encode(row) for row in stages)
    write(out/"stage-drains.jsonl",recorded)
    result=dict(verified,scope="local synthetic; not hosted acceptance",source_commit=args.expected_commit,
                accepted_parent_runs=1,parent=parents[0],sdk="0.6.3",source_members_checked=len(checked),source_sha256=checked,
                integration_script_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),provider_calls=0,
                in_memory_mock_prompts=len(model.invocations),
                sdk_lock_sha256=sha256((KIT/"requirements-linux-aarch64-py312.lock").read_bytes()).hexdigest(),
                participant_namespaces=len(stages),no_scorer_mount=len(stages),drained_stages=len(stages),
                confirmed_reaps=sum(s["reaped"] for s in stages),
                nonzero_descendants=sum(s["nonzero_descendants"] for s in stages),
                natural_monitor_reaps=sum(s["status"]=="unclosed_children" for s in stages),
                forced_kills=sum(s["killed"] for s in stages),scorer_namespace=1,isolated_scorer=score_results[0],
                reference_synthetic_pnl=run.result,live_elapsed_ns=rows[-1]["durable_ns"]-ledger["live_start_ns"],
                dns_or_connect_calls=0,blocked_ipv6_capability_checks=len(blocked),
                raw_sha256=raw_digest,host_ledger_sha256=ledger_digest,stage_drains_sha256=sha256(recorded).hexdigest())
    write(out/"integration.json",encode(result))
    print(json.dumps(result,sort_keys=True))

if __name__=="__main__":main()
