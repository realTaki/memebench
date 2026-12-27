"""No actual model/network. Prospective block receipt and next independent case."""
import asyncio
import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tasks._harbor.provider_block import POLICY, MESSAGE, MESSAGE_SHA, verify_meter
from tasks._harbor.outcome import classify, receipt_is_no_answer
from tasks.copy_trading_zeroshot.harbor_batch import participant_receipt, reconcile_trial

MODEL="gpt-6-luna"
BLOCK={"policy":POLICY,"kind":"exact_message","message":MESSAGE}

def simple_rows():
    return [{"event":"http","request":"a","status":200},
            {"event":"provider_error","request":"a","error_code":"invalid_request_error","error_message_sha256":MESSAGE_SHA,
             "error_message_bytes":16,"requested_model":MODEL,"role":"parent","provider_block":BLOCK,"usage":None}]

def pi_rows():
    rows=simple_rows()
    for key in ("error_message_sha256","error_message_bytes"):rows[-1].pop(key)
    rows[-1]["role"]="main"
    return rows

def codex_rows():
    shared={"request":"a","source":"codex-sdk-turn","requested_model":MODEL,"role":"parent","web_search_mode":"disabled"}
    return [{**shared,"event":"native.turn.requested"},{**shared,"event":"native.turn.failed","provider_block":BLOCK}]

class ProviderBlockTest(unittest.TestCase):
    def setUp(self):self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
    def meter(self,rows,path=None):
        p=path or self.root/'meter.jsonl';p.parent.mkdir(parents=True,exist_ok=True);p.write_text(''.join(json.dumps(r)+'\n' for r in rows));return p
    def test_exact_three_transport_profiles_and_unknown_usage(self):
        for harness,rows in (("simple-agent",simple_rows()),("pi-agent-session",pi_rows()),("codex-sdk",codex_rows())):
            with self.subTest(harness=harness):
                for model in ("gpt-6-luna","gpt-6.3-astra","gpt-6.2-sol","gpt-6.1-terra"):
                    actual=[{**r,**({"requested_model":model} if "requested_model" in r else {})} for r in rows]
                    p=self.meter(actual);proof=verify_meter(p,harness,model)
                    self.assertEqual(proof["meter_sha256"],hashlib.sha256(p.read_bytes()).hexdigest());self.assertEqual(proof["blocked_requests"],1)
                    self.assertNotIn("usage",proof)
    def test_typed_content_filter_and_http_block(self):
        raw=simple_rows();raw[1]={"event":"response.incomplete","request":"a","status":"incomplete","incomplete_reason":"content_filter","requested_model":MODEL,"role":"parent","provider_block":{"policy":POLICY,"kind":"content_filter"}}
        self.assertEqual(verify_meter(self.meter(raw),"simple-agent",MODEL)["kind_counts"],{"content_filter":1})
        raw=simple_rows();raw=[{**raw[0],**raw[1],"event":"http","status":403}]
        self.assertEqual(verify_meter(self.meter(raw),"simple-agent",MODEL)["blocked_requests"],1)
    def test_reject_old_hash_generic_wrong_role_model_rate_duplicate_late(self):
        old=simple_rows();old[1].pop("provider_block")
        variants=[old, [{**simple_rows()[0],"status":429},simple_rows()[1]],simple_rows()+[{"event":"http","request":"b","status":200}],
                  simple_rows()+[simple_rows()[1]], [{**simple_rows()[0]}, {**simple_rows()[1],"error_message_sha256":"0"*64}],
                  [simple_rows()[0],{**simple_rows()[1],"requested_model":"other"}],
                  [simple_rows()[0],{**simple_rows()[1],"role":"modeling"}],
                  [simple_rows()[0],{**simple_rows()[1],"error_code":"rate_limit_exceeded"}],
                  [simple_rows()[0],{**simple_rows()[1],"provider_block":{**BLOCK,"message":"Request blocked. extra"}}],
                  [{"event":"http","request":"unresolved","status":200},*simple_rows()]]
        for rows in variants:
            with self.subTest(rows=len(rows)):
                with self.assertRaises(ValueError):verify_meter(self.meter(rows),"simple-agent",MODEL)
        self.assertEqual(classify({"reason":"provider_blocked","status":"error","auth_mode":"subscription_oauth","usage":{"metered_requests":1}},"",1)[:2],("infrastructure","provider_blocked"))
        self.assertFalse(receipt_is_no_answer({"reason":"provider_blocked","status":"no_answer","auth_mode":"subscription_oauth","follow":None,"usage":{}}))
    def test_actual_harbor_agent_return_path_advances_independent_case(self):
        from tasks._harbor.harbor_agent import LunaHarness
        text="Invented task fixture";digest=hashlib.sha256(text.encode()).hexdigest()
        proof=verify_meter(self.meter(simple_rows()),"simple-agent",MODEL)
        raw=[{"harness":"simple-agent","status":"no_answer","follow":None,"reason":"provider_blocked","provider_block":proof,
              "auth_mode":"subscription_oauth","usage":{"requests":1,"metered_requests":0},"task_instruction_sha256":digest},
             {"harness":"simple-agent","follow":True,"auth_mode":"subscription_oauth","usage":{"requests":1,"metered_requests":1},"task_instruction_sha256":digest}]
        calls=[]
        for i,receipt in enumerate(raw,1):
            host=object.__new__(LunaHarness);host.logs_dir=self.root/f"harbor{i}";host.logs_dir.mkdir()
            host.harness="simple-agent";host.model_name=MODEL;host.task_instruction_version="fixture";host.task_instruction_sha256=digest
            class Environment:
                async def exec(self,command,cwd):
                    calls.append((i,cwd));return SimpleNamespace(return_code=0,stdout=json.dumps(receipt),stderr="")
            context=SimpleNamespace();asyncio.run(host.run(text,Environment(),context))
            self.assertEqual((host.logs_dir/"exit-code.txt").read_text(),"0\n")
            self.assertEqual(json.loads((host.logs_dir/"inference.json").read_text()),receipt)
            self.assertEqual(context.metadata["no_answer_reason"],"provider_blocked" if i==1 else None)
        self.assertEqual(len(calls),2)

    def test_blocked_then_next_independent_case_no_submit_false(self):
        from tasks._harbor import participant
        from tasks._harbor import provider_block
        prompt="Invented local fixture only."
        job={"task_instruction":prompt,"task_instruction_sha256":hashlib.sha256(prompt.encode()).hexdigest(),"task_instruction_version":"fixture","model":MODEL,"effort":"medium"}
        meter=self.meter(simple_rows());calls=[]
        async def decision(name,args):calls.append((name,args.copy()));return {"accepted":True}
        blocked={"status":"error","follow":None,"reason":"provider_blocked","auth_mode":"subscription_oauth","usage":{"requests":1,"metered_requests":0},"task_instruction_sha256":job["task_instruction_sha256"]}
        success={"follow":True,"usage":{"requests":1,"metered_requests":1},"auth_mode":"subscription_oauth","task_instruction_sha256":job["task_instruction_sha256"]}
        for i,raw in ((1,blocked),(2,success)):
            # A fresh disposable Agent meter per independent case; no replay.
            if i==2:meter=self.meter([])
            out=io.StringIO()
            with patch.object(participant,"outer_check"),patch.object(participant,"NATIVE_TOOLS_PATH",str(self.root/"native-tools.jsonl")),patch.object(participant,"decision",decision),patch.object(provider_block,"METER",meter),patch.object(provider_block,"observed_block",lambda:i==1),patch.object(participant.sys,"stdin",io.StringIO(json.dumps(job))),patch.object(participant.sys,"stdout",out),patch.object(participant.subprocess,"run",return_value=SimpleNamespace(returncode=1 if i==1 else 0,stderr="",stdout=json.dumps(raw))),patch("tasks._harbor.session_log.SessionLog",side_effect=OSError):
                participant.run("simple-agent")
            got=json.loads(out.getvalue())
            if i==1:
                self.assertEqual((got["status"],got["follow"],got["reason"]),("no_answer",None,"provider_blocked"))
                folder=self.root/'case1';(folder/'agent').mkdir(parents=True);(folder/'agent/inference.json').write_text(json.dumps(got));(folder/'agent/task-instruction.json').write_text(json.dumps({"task_instruction_sha256":job["task_instruction_sha256"]}));self.meter(simple_rows(),folder/'artifacts/evidence/provider.jsonl')
                accepted=participant_receipt(folder,harness="simple-agent",model=MODEL,block_policy=POLICY)
                trial={"agent_execution":{"started_at":"2026-01-01T00:00:00Z","finished_at":"2026-01-01T00:00:05Z"}}
                record={"item":1,"sample_id":"01","release":None,"synthetic":False,"status":"unanswered","follow":None,"submitted_at":None}
                row=reconcile_trial(trial,record,timeout=300,expected=record,synthetic=False,participant_no_answer=accepted)
                self.assertEqual((row["status"],row["follow"],row["no_answer_reason"]),("no_answer",False,"provider_blocked"))
                with self.assertRaises(ValueError):participant_receipt(folder,harness="simple-agent",model=MODEL)
                with self.assertRaises(ValueError):reconcile_trial(trial,{**record,"status":"submitted","follow":True,"submitted_at":"2026-01-01T00:00:01Z"},timeout=300,expected=record,synthetic=False,participant_no_answer=accepted)
            else:self.assertEqual(got["follow"],True)
        self.assertEqual(calls,[("get_case",{}),("get_case",{}),("submit_follow",{"follow":True})])
