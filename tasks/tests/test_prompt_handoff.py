"""Native Harbor hands the exact effective task block to every configured Harness."""
from hashlib import sha256
from pathlib import Path
import asyncio
import json
import shlex
import tempfile
import unittest
import io
import sys
from contextlib import asynccontextmanager,redirect_stdout,redirect_stderr
from unittest.mock import patch
import httpx
from types import SimpleNamespace
from harbor.models.task.task import Task
from tasks._harbor.harbor_agent import LunaHarness,LunaModelingHarness
from tasks._harbor.native_profile import MODELS,HARNESSES,expected_auth_mode

TASKS=Path(__file__).resolve().parents[1]

class Handoff(unittest.TestCase):
    def test_same_sanitized_optional_templates(self):
        header="## Optional reference method and prompt templates (sanitized examples)"
        appendices=[(TASKS/mode/"harbor/instruction.md").read_text().split(header,1)[1]
                    for mode in ("copy_trading_zeroshot","copy_trading_modeling")]
        self.assertEqual(*appendices)
        self.assertEqual(appendices[0].count("```text"),6)
        self.assertIn("ignore",appendices[0])
        self.assertIn("no filled-in examples",appendices[0])
        for reference in ("http://","https://","arxiv","ssrn","github"):
            self.assertNotIn(reference,appendices[0].lower())

    def test_real_harbor_instruction_argument_is_forwarded(self):
        for mode,Agent in (("copy_trading_zeroshot",LunaHarness),("copy_trading_modeling",LunaModelingHarness)):
            task=Task(TASKS/mode/"harbor")
            original=task.instruction.replace("{{SEED}}","42").replace("{{SIZE}}","200").replace("{{FIT_SECONDS}}","1800").replace("{{LIVE_SECONDS}}","6000")
            profiles=[(h,model) for h in HARNESSES for model in MODELS]
            for h,model in profiles:
                digests=[]
                for text in (original,original+"\nFixture-only harmless extra line.\n"):
                    with tempfile.TemporaryDirectory() as tmp:
                        expected=sha256(text.encode()).hexdigest()
                        # Exercise the actual Harbor agent run() path without a model/environment.
                        a=object.__new__(Agent)
                        a.logs_dir=Path(tmp);a.harness=h;a.model_name=model;a.task_instruction_version="paper-aligned-copy-pnl-v3";a.task_instruction_sha256=expected
                        a.seed=42;a.size=200
                        class Env:
                            async def exec(self,command,cwd=None):
                                delivered=json.loads(shlex.split(command)[2])
                                self_outer.assertEqual(delivered["task_instruction"],text)
                                self_outer.assertEqual(delivered["model"],model)
                                self_outer.assertEqual(delivered["task_instruction_sha256"],expected)
                                digests.append(sha256(delivered["task_instruction"].encode()).hexdigest())
                                receipt={"status":"complete" if mode=="copy_trading_modeling" else "answered","auth_mode":expected_auth_mode(model),"usage":{},"task_instruction_sha256":expected}
                                return SimpleNamespace(return_code=0,stdout=json.dumps(receipt),stderr="")
                        self_outer=self
                        asyncio.run(a.run(text,Env(),SimpleNamespace()))
                        with self.assertRaises(ValueError):a.instruction_job(text+"unexpected replacement")
                self.assertNotEqual(*digests)
    def test_modeling_harbor_real_merged_stream_failure(self):
        from harbor.environments.docker.docker import DockerEnvironment
        secret="PRIVATE_PROVIDER_OR_MCP_DATA"
        fault={"stage":"bridge_reported_error","tool":"current_signal","request_number":332,
               "bridge_stage":"call_tool","exception_kinds":["ReadError"],"exception_kind":"Error",
               "pipe_error":None,"child_exit_code":None,"raw_message":secret}
        native={"event":"modeling_native_error","harness":"simple-agent","reason":"mcp_transport_error",
                "exception_kind":"Error","fault":fault}
        failed={"harness":"simple-agent","status":"failed","reason":"mcp_transport_error",
                "fault":fault,"usage":{"requests":4,"metered_requests":3,"input_tokens":None,"raw":secret}}
        async def capture():
            # Use the actual Harbor collector and the exact stderr→stdout
            # merge its Docker environment uses, not a fabricated empty log.
            output="import sys;print("+repr(secret)+",file=sys.stderr);print("+repr(json.dumps(native))+",file=sys.stderr);print("+repr(json.dumps(failed))+");sys.exit(1)"
            proc=await asyncio.create_subprocess_exec(sys.executable,"-c",output,
                stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.STDOUT)
            return await DockerEnvironment._collect_buffered_output(proc,timeout_sec=5)
        result=asyncio.run(capture())
        self.assertIsNone(result.stderr)
        self.assertEqual(result.return_code,1)
        self.assertRaises(ValueError,json.loads,result.stdout)
        with tempfile.TemporaryDirectory() as tmp:
            a=object.__new__(LunaModelingHarness);a.logs_dir=Path(tmp);a.harness="simple-agent";a.model_name="gpt-6.1-terra"
            text="fixture";a.task_instruction_version="fixture";a.task_instruction_sha256=sha256(text.encode()).hexdigest()
            a.seed=42;a.size=500
            class Env:
                async def exec(self,*args,**kwargs):return result
            with self.assertRaisesRegex(RuntimeError,"Modeling harness stopped"):
                asyncio.run(a.run(text,Env(),SimpleNamespace()))
            raw=(Path(tmp)/"diagnostic.txt").read_text();r=json.loads(raw)
            self.assertNotIn(secret,raw);self.assertEqual(r["exit_code"],1)
            self.assertEqual(r["reason"],"structured_adapter_error")
            self.assertEqual(len(r["diagnostics"]),2)
            self.assertEqual(r["diagnostics"][0]["fault"]["exception_kinds"],["ReadError"])
            self.assertEqual(r["diagnostics"][0]["fault"]["tool"],"current_signal")
            self.assertEqual(r["diagnostics"][1]["usage"],{"requests":4,"metered_requests":3,"input_tokens":None})
            self.assertFalse((Path(tmp)/"inference.json").exists())
            # If Docker really supplied no output, preserve that concrete fact.
            result.stdout=None
            with self.assertRaises(RuntimeError):asyncio.run(a.run(text,Env(),SimpleNamespace()))
            self.assertEqual(json.loads((Path(tmp)/"diagnostic.txt").read_text())["reason"],"no_structured_adapter_error")

    def test_modeling_harbor_real_merged_recovered_success(self):
        from harbor.environments.docker.docker import DockerEnvironment
        from tasks._harbor.harbor_agent import modeling_completion_receipt
        # The prefix matches the actual redacted recovered diagnostic class.
        # This complete JSON is explicitly a synthetic fixture, not recovered
        # stdout from a prior model job.
        diagnostic={"event":"modeling_bridge_error","fault":{"stage":"call_tool","exception_kinds":["ReadError"]}}
        text="fixture";digest=sha256(text.encode()).hexdigest()
        receipt={"harness":"simple-agent","status":"complete","submitted":500,
                 "auth_mode":"subscription_oauth","usage":{},"task_instruction_version":"fixture",
                 "task_instruction_sha256":digest,"session_log":{"events":4089,"complete":True}}
        async def capture():
            script="import sys;print("+repr(json.dumps(diagnostic))+",file=sys.stderr,flush=True);print("+repr(json.dumps(receipt))+",flush=True)"
            proc=await asyncio.create_subprocess_exec(sys.executable,"-c",script,
                stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.STDOUT)
            return await DockerEnvironment._collect_buffered_output(proc,timeout_sec=5)
        actual=asyncio.run(capture())
        self.assertEqual(actual.return_code,0);self.assertIsNone(actual.stderr)
        with self.assertRaises(ValueError):json.loads(actual.stdout)
        with tempfile.TemporaryDirectory() as tmp:
            a=object.__new__(LunaModelingHarness);a.logs_dir=Path(tmp);a.harness="simple-agent";a.model_name="gpt-6.1-terra"
            a.task_instruction_version="fixture";a.task_instruction_sha256=digest;a.seed=42;a.size=500
            class Env:
                async def exec(self,*args,**kwargs):return actual
            asyncio.run(a.run(text,Env(),SimpleNamespace()))
            self.assertEqual(json.loads((Path(tmp)/"inference.json").read_text()),receipt)
            self.assertEqual((Path(tmp)/"exit-code.txt").read_text(),"0\n")
        bad=[(1,[diagnostic,receipt]),(0,[diagnostic,{**receipt,"status":"failed"}]),
             (0,[diagnostic,{**receipt,"submitted":499}]),(0,[diagnostic,{**receipt,"harness":"other"}]),
             (0,[diagnostic,{**receipt,"task_instruction_sha256":"other"}]),(0,[receipt,receipt]),
             (0,[diagnostic,receipt,diagnostic]),(0,[{"event":"unknown"},receipt]),
             (0,[{"event":"modeling_bridge_error","fault":{"stage":"call_tool","exception_kinds":["ValueError"]}},receipt]),
             (0,[diagnostic,{**receipt,"session_log":{"complete":False,"events":4089}}])]
        for rc,lines in bad:
            result=SimpleNamespace(return_code=rc,stdout="".join(json.dumps(x)+"\n" for x in lines))
            self.assertEqual(modeling_completion_receipt(result,"simple-agent",500,"fixture",digest),{})
        malformed=SimpleNamespace(return_code=0,stdout="{bad json}\n"+json.dumps(receipt))
        self.assertEqual(modeling_completion_receipt(malformed,"simple-agent",500,"fixture",digest),{})

    def test_modeling_bridge_real_error_stages(self):
        from tasks.copy_trading_modeling.agent import bridge
        secret="PRIVATE_TEST_REQUEST_VALUE"
        @asynccontextmanager
        async def fake_http(*args,**kwargs):
            yield object()
        @asynccontextmanager
        async def fake_stream(*args,**kwargs):
            yield (None,None,None)
        class FakeResult:
            def model_dump(self,**kwargs):raise ValueError(secret)
        def execute(mode,line):
            class Session:
                async def initialize(self):
                    if mode=="initialize":raise httpx.ConnectError(secret)
                async def list_tools(self):return SimpleNamespace(tools=[SimpleNamespace(name="session_status",description="",inputSchema={})])
                async def call_tool(self,*args):
                    if mode=="read":raise ExceptionGroup(secret,[httpx.ReadError(secret),httpx.RemoteProtocolError(secret)])
                    return FakeResult()
            @asynccontextmanager
            async def fake_session(*args,**kwargs):yield Session()
            stdout,stderr=io.StringIO(),io.StringIO()
            async def fixture_read(fn):return fn()
            with patch.object(bridge.asyncio,"to_thread",fixture_read),patch.object(bridge.httpx,"AsyncClient",fake_http),patch.object(bridge,"streamable_http_client",fake_stream),patch.object(bridge,"ClientSession",fake_session),patch.object(sys,"stdin",io.StringIO(line)),redirect_stdout(stdout),redirect_stderr(stderr):
                try:asyncio.run(bridge.main())
                except Exception:pass
            return stdout.getvalue(),stderr.getvalue()
        for mode,stage,kinds in [("read","call_tool",["ReadError","RemoteProtocolError"]),("serialize","serialize_result",["ValueError"])]:
            stdout,stderr=execute(mode,'{"id":332,"name":"current_signal","arguments":{"private":"'+secret+'"}}\n')
            self.assertNotIn(secret,stdout+stderr)
            r=json.loads(stdout.splitlines()[-1]);self.assertEqual(r["id"],332);self.assertEqual(r["transport_error"],"mcp_call_failed")
            self.assertEqual(r["fault"],{"stage":stage,"exception_kinds":kinds})
        for mode,stage,kinds,line in [("initialize","initialize",["ConnectError"],""),("parse","decode_request",["JSONDecodeError"],secret)]:
            stdout,stderr=execute(mode,line)
            self.assertNotIn(secret,stdout+stderr)
            self.assertEqual(json.loads(stderr)["fault"],{"stage":stage,"exception_kinds":kinds})

if __name__=="__main__":unittest.main()
