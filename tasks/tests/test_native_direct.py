import json
import tempfile
import tomllib
import unittest
from pathlib import Path
from tasks._harbor.zeroshot_job import prepare
from tasks._harbor.meter import summarize, identity_evidence

class NativeDirect(unittest.TestCase):
    def test_agent_only_runtime_credential_and_artifact(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"task"
            template=Path(__file__).resolve().parents[1]/"copy_trading_zeroshot/harbor"
            prepare(template,p,[1],size=1,persistent=True,provider=True,agent_auth=True,query_files=True)
            yml=(p/"case-001/environment/docker-compose.yaml").read_text()
            self.assertIn("source: ${MEME_AUTH_FILE:?}\n        target: /run/memebench/native-auth.json\n        read_only: true",yml)
            self.assertEqual(yml.count("    volumes:"),1)
            self.assertNotIn("provider-auth",yml)
            self.assertIn("${MEME_AGENT_TELEMETRY:?}/case-001/provider.jsonl",yml)
            self.assertIn("target: /tmp/memebench-provider.jsonl",yml)
            doc=tomllib.loads((p/"case-001/task.toml").read_text())
            self.assertIn({"source":"/tmp/memebench-provider.jsonl","destination":"evidence/provider.jsonl","service":"main"},doc["artifacts"])
            self.assertIn({"source":"/evidence/result.json","service":"mcp-server"},doc["artifacts"])
            self.assertEqual(doc["agent"]["timeout_sec"],300.0)
    def test_native_sdk_turn_usage_not_wire_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"meter"
            rows=[{"event":"native.turn.requested","request":"abc","requested_model":"gpt-6-luna","source":"codex-sdk-turn"},
                  {"event":"native.turn.completed","request":"abc","requested_model":"gpt-6-luna","source":"codex-sdk-turn","usage":{"input_tokens":100,"output_tokens":8,"cached_input_tokens":70}}]
            path.write_text("\n".join(map(json.dumps,rows)))
            m=summarize([path,path])
            self.assertEqual(m["native_turns_completed"],1)
            self.assertEqual((m["http_requests"],m["terminal_responses"]),(0,0))
            self.assertEqual(m["cache_token_hit_rate"],.7)
            self.assertIsNone(m["cache_request_hit_rate"])
            self.assertIsNone(identity_evidence(m,"codex-sdk","gpt-6-luna"))
            with self.assertRaises(ValueError):identity_evidence(m,"pi-agent-session","gpt-6-luna")
            with self.assertRaises(ValueError):identity_evidence(m,"codex-sdk","other")
    def test_recovered_simple_http429_counts_attempt_but_not_tokens_or_extra_answer(self):
        from datetime import datetime, timedelta, timezone
        from tasks.copy_trading_zeroshot.harbor_batch import reconcile_trial
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"meter"
            rows=[{"event":"http","request":"rejected","status":429,"usage":None,"retry_after":{"retry-after":"3"}},
                  {"event":"http","request":"accepted","status":200},
                  {"event":"response.completed","request":"accepted","model":"gpt-6.3-astra","status":"completed","usage":{"input_tokens":100,"output_tokens":8,"cached_input_tokens":50}}]
            path.write_text("\n".join(map(json.dumps,rows)))
            measured=summarize([path,path])
            self.assertEqual(measured["http_status_counts"],{"200":1,"429":1})
            self.assertEqual((measured["http_requests"],measured["terminal_responses"],measured["missing_terminal_responses"]),(2,1,1))
            self.assertEqual((measured["input_tokens_reported"],measured["output_tokens_reported"],measured["cached_input_tokens"]),(100,8,50))
            self.assertEqual(identity_evidence(measured,"simple-agent","gpt-6.3-astra"),"gpt-6.3-astra")
            start=datetime(2026,12,25,tzinfo=timezone.utc)
            trial={"agent_execution":{"started_at":start.isoformat(),"finished_at":(start+timedelta(seconds=5)).isoformat()},"exception_info":None}
            expected={"item":1,"sample_id":"a"*32,"release":None}
            receipt={**expected,"synthetic":True,"status":"submitted","follow":True,"submitted_at":(start+timedelta(seconds=4)).isoformat()}
            answered=reconcile_trial(trial,receipt,timeout=300,expected=expected,synthetic=True)
            self.assertEqual((answered["status"],answered["follow"],answered["seconds"]),("answered",True,4.0))
    def test_no_provider_route_in_mcp(self):
        root=Path(__file__).resolve().parents[1]/"_harbor"
        self.assertNotIn("backend-api", (root/"serve.py").read_text())
        self.assertNotIn("MEME_AUTH_FILE",(root/"job_session.py").read_text())
        self.assertNotIn("async def relay",(root/"provider.py").read_text())
