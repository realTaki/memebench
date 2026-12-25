"""Host-only failure review tests; no model request or Docker."""
from datetime import datetime, timezone, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest

from tasks._harbor.provider_recovery import review
from tasks._harbor.provider import safe_error_code
from tasks.copy_trading_zeroshot.harbor_batch import reviewed_provider_failure


def put(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj)+"\n")


class ProviderRecovery(unittest.TestCase):
    def fixture(self,root,*,next_trial=True,failed_code="server_error"):
        j=root/"new"; d=j/"case-004__fixture"; e=d/"artifacts/evidence"
        (j/"private").mkdir(parents=True)
        start=datetime(2026,1,1,tzinfo=timezone.utc)
        r={"id":"original","agent_execution":{"started_at":start.isoformat(),
           "finished_at":(start+timedelta(seconds=20)).isoformat()},"exception_info":{"exception_type":"RuntimeError"},
           "verifier_result":None}
        decision={"item":4,"status":"unanswered","follow":None,"submitted_at":None}
        put(d/"result.json",r);put(e/"result.json",decision)
        resources={name:{"cpus":cpu,"memory_bytes":gib*1024**3,"memory_and_swap_bytes":gib*1024**3,
                   "kernel_cgroup":{"cpus":cpu,"memory_bytes":gib*1024**3,"swap_bytes":0}}
                   for name,cpu,gib in (("main",1,6),("mcp-server",2,8))}
        put(d/"resources.json",resources)
        (d/"agent").mkdir();(d/"agent/exit-code.txt").write_text("1\n")
        (d/"agent/diagnostic.txt").write_text('Adapter infrastructure: {"reason": "provider_error"}')
        (e/"query-events.jsonl").write_text('{"event":"dispatch","request":"q"}\n{"event":"completed","request":"q"}\n')
        (e/"query-audit.jsonl").write_text("{}\n")
        events=[{"event":"http","request":"a","status":200,"quota":{"p":"10"}},
                {"event":"response.completed","request":"a","model":"gpt-6-luna","status":"completed",
                 "usage":{"input_tokens":100,"output_tokens":10,"cached_input_tokens":30}},
                {"event":"http","request":"b","status":200,"quota":{"p":"10"}},
                {"event":"response.failed","request":"b","model":"gpt-6-luna","status":"failed","usage":{},
                 "error_code":failed_code}]
        (e/"provider.jsonl").write_text("".join(json.dumps(x)+"\n" for x in events))
        put(j/"stopped.json",{"trial":d.name,"error":"RuntimeError","provider_status":[],"model_mismatch":False})
        put(j/"batch-plan.json",{"evaluation_protocol":"local-query-artifact-native-v2"})
        if next_trial:put(j/"case-005__cancelled/result.json",{"exception_info":{"exception_type":"CancelledError"},"agent_execution":None})
        return j,d,r,decision

    def test_exact_failure_once_and_verified_reader(self):
        with TemporaryDirectory() as td:
            j,d,r,decision=self.fixture(Path(td));out=review(j)
            self.assertEqual(out["item"],4)
            doc=json.loads((j/"private/provider-infrastructure-review.json").read_text())
            self.assertEqual(doc["reported_usage"]["input_tokens_reported"],100)
            self.assertEqual(doc["reported_usage"]["cache_missing_responses"],1)
            self.assertEqual(reviewed_provider_failure(j,d,r,decision)["actual_provider_requests"],2)
            with self.assertRaises(ValueError):review(j)

    def test_native_websocket_error_one_bounded_recovery(self):
        for code in ("other","rate_limit_exceeded","authentication_error"):
            with self.subTest(code=code),TemporaryDirectory() as td:
                j,d,r,decision=self.fixture(Path(td));e=d/"artifacts/evidence"
                put(j/"batch-plan.json",{"evaluation_protocol":"local-query-artifact-native-direct-pnl-v5",
                                         "harness":"pi-agent-session","requested_model":"gpt-6-luna"})
                meter=e/"provider.jsonl"
                records=[json.loads(x) for x in meter.read_text().splitlines()]
                rows=[records[1],{"event":"provider_error","request":"b","error_code":code}]
                meter.write_text("".join(json.dumps(x)+"\n" for x in rows))
                (d/"agent/diagnostic.txt").write_text('Adapter infrastructure: '+json.dumps(
                    {"reason":"provider_error","diagnostics":[{"failures":[{"layer":"provider_completion",
                     "stop_reason":"error","provider":{"terminal_event":"error","error_code":code},
                     "http_status":None,"signal_aborted":False}]}]}))
                if code!="other":
                    with self.assertRaises(ValueError):review(j)
                else:
                    review(j)
                    result=reviewed_provider_failure(j,d,r,decision)
                    self.assertEqual(result["reason"],"upstream_native_ws_error_without_terminal")
                    self.assertEqual(result["actual_provider_requests"],2)
                    self.assertEqual(result["failed_terminal_usage"],"not_reported")
                    with self.assertRaises(ValueError):review(j)

    def test_final_ordinal_without_successor(self):
        with TemporaryDirectory() as td:
            j,d,r,decision=self.fixture(Path(td),next_trial=False);review(j)
            self.assertEqual(reviewed_provider_failure(j,d,r,decision)["item"],4)

    def test_never_repeat_same_ordinal_in_prior_chain(self):
        with TemporaryDirectory() as td:
            root=Path(td);j,d,r,decision=self.fixture(root)
            prior=root/"old";old=prior/d.name/"artifacts/evidence/provider.jsonl"
            put(old,{"event":"http","request":"old"})
            put(j/"private/resume.json",{"prior_jobs":[str(prior)]})
            with self.assertRaisesRegex(ValueError,"earlier attempt"):review(j)

    def test_reject_auth_rate_context_and_sealed_answer(self):
        for code in ("rate_limit_exceeded","authentication_error","context_length_exceeded"):
            with self.subTest(code=code),TemporaryDirectory() as td:
                j,d,r,decision=self.fixture(Path(td),failed_code=code)
                with self.assertRaisesRegex(ValueError,"nontransient"):review(j)
        with TemporaryDirectory() as td:
            j,d,r,decision=self.fixture(Path(td))
            put(d/"artifacts/evidence/result.json",{**decision,"status":"submitted","follow":True})
            with self.assertRaisesRegex(ValueError,"sealed"):review(j)

    def test_reject_timeout_http_rejection_and_later_answer(self):
        for kind in ("timeout","rejected","later"):
            with self.subTest(kind=kind),TemporaryDirectory() as td:
                j,d,r,decision=self.fixture(Path(td))
                if kind=="timeout":
                    put(j/"stopped.json",{"trial":d.name,"error":"AgentTimeoutError","provider_status":[],"model_mismatch":False})
                elif kind=="rejected":
                    put(j/"stopped.json",{"trial":d.name,"error":"RuntimeError","provider_status":[429],"model_mismatch":False})
                else:put(j/"case-005__cancelled/result.json",{"agent_execution":{"started_at":"actual"}})
                with self.assertRaises(ValueError):review(j)

    def test_reject_quota_exhaustion_or_missing_terminal(self):
        for kind in ("quota","missing"):
            with self.subTest(kind=kind),TemporaryDirectory() as td:
                j,d,r,decision=self.fixture(Path(td))
                meter=d/"artifacts/evidence/provider.jsonl"
                events=[json.loads(x) for x in meter.read_text().splitlines()]
                if kind=="quota":events[0]["quota"]["p"]="100"
                else:events.pop(1)
                meter.write_text("".join(json.dumps(x)+"\n" for x in events))
                with self.assertRaises(ValueError):review(j)

    def test_later_error_code_and_privacy(self):
        self.assertEqual(safe_error_code({"response":{"error":{"code":"rate_limit_exceeded","message":"secret"}}}),"rate_limit_exceeded")
        self.assertEqual(safe_error_code({"error":{"code":"secret arbitrary value"}}),"other")
        with TemporaryDirectory() as td:
            j,d,r,decision=self.fixture(Path(td))
            with (d/"artifacts/evidence/provider.jsonl").open("a") as f:
                f.write('{"event":"provider_error","request":"b","error_code":"insufficient_quota"}\n')
            with self.assertRaisesRegex(ValueError,"nontransient"):review(j)

if __name__=="__main__":
    unittest.main()
