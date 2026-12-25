"""Offline reviewed 429 proof tests. No account access or model calls."""
from datetime import datetime, timezone, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
from unittest.mock import patch

from tasks._harbor.rate_limit_recovery import quota_permits, valid_429, empty_successor_files, STATUS_NAME
from tasks._harbor.provider_recovery import review
from tasks.copy_trading_zeroshot.harbor_batch import reviewed_provider_failure
from tasks.tests import test_harbor_provider_recovery as fixtures


class RateLimitRecovery(unittest.TestCase):
    def test_ordinary_permission_not_percentage_inference(self):
        now=datetime(2026,1,1,tzinfo=timezone.utc)
        doc={"native_cli":"codex account/rateLimits/read","same_pi_native_oauth_account":True,
             "ordinaryUsageAllowed":True,"model_calls":0,"reserve_fallback":False,
             "read_at_utc":(now+timedelta(seconds=1)).isoformat(),
             "default":{"spendControlReached":False,"rateLimitReachedType":None,"primary":{"usedPercent":23}}}
        self.assertTrue(quota_permits(doc,now.isoformat()))
        for bad in ({"ordinaryUsageAllowed":None},{"ordinaryUsageAllowed":False},{"same_pi_native_oauth_account":False},
                    {"reserve_fallback":True},{"model_calls":1},{"read_at_utc":now.isoformat()},
                    {"default":{"spendControlReached":True}},{"default":{"rateLimitReachedType":"rateLimitReached"}},
                    {"default":{"primary":{"usedPercent":100}}}):
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                quota_permits({**doc,**bad},now.isoformat())

    def test_explicit_429_once_and_hash_bound_reader(self):
        with TemporaryDirectory() as td:
            j,d,r,decision=fixtures.ProviderRecovery().fixture(Path(td),next_trial=False)
            e=d/"artifacts/evidence"
            events=[json.loads(line) for line in (e/"provider.jsonl").read_text().splitlines()]
            events=events[:3];events[-1]["status"]=429
            (e/"provider.jsonl").write_text("".join(json.dumps(x)+"\n" for x in events))
            (d/"agent/diagnostic.txt").write_text('Adapter infrastructure: {"reason":"unclassified_infrastructure","diagnostics":[{"failure": "incomplete_response", "provider_event": "absent", "http_status": 429}]}')
            fixtures.put(j/"stopped.json",{"trial":d.name,"error":"RuntimeError","provider_status":[429],"model_mismatch":False})
            fixtures.put(j/"batch-plan.json",{"evaluation_protocol":"local-query-artifact-native-direct-pnl-v5",
                                    "requested_model":"gpt-6-luna","harness":"simple-agent"})
            status=j/"private"/STATUS_NAME
            fixtures.put(status,{"native_cli":"codex account/rateLimits/read","same_pi_native_oauth_account":True,
                        "ordinaryUsageAllowed":True,"model_calls":0,"reserve_fallback":False,
                        "read_at_utc":"2026-01-01T00:01:00Z",
                        "default":{"spendControlReached":False,"rateLimitReachedType":None,"primary":{"usedPercent":23}}})
            with self.assertRaisesRegex(ValueError,"subscription"):
                review(j)  # ordinary automatic pathway still blocks HTTP429
            # Exact original production job binding is independently checked
            # on the archived real plan; this fixture invents only its path.
            with patch("tasks._harbor.rate_limit_recovery.exact_original",return_value={}):
                result=review(j,ordinary_status=status)
                self.assertEqual(result["item"],4)
                recovered=reviewed_provider_failure(j,d,r,decision)
                self.assertEqual(recovered["actual_provider_requests"],2)
                self.assertEqual(recovered["failed_terminal_usage"],"not_reported")
                with self.assertRaises(ValueError):
                    review(j,ordinary_status=status)
                status.write_text("{}\n")
                with self.assertRaisesRegex(ValueError,"status receipt changed"):
                    reviewed_provider_failure(j,d,r,decision)

    def test_empty_scheduler_successor_not_fabricated(self):
        with TemporaryDirectory() as td:
            j=Path(td);nxt=j/"case-154__fixture";nxt.mkdir()
            (nxt/"trial.log").touch()
            t=j/"private/agent-telemetry/case-154";t.mkdir(parents=True)
            for name in ("native-tools.jsonl","provider.jsonl","session.jsonl"):
                (t/name).touch()
            self.assertEqual(len(empty_successor_files(j,nxt.name)),4)
            (t/"provider.jsonl").write_text('{"event":"http"}\n')
            with self.assertRaisesRegex(ValueError,"consumed"):
                empty_successor_files(j,nxt.name)


if __name__=="__main__":
    unittest.main()
