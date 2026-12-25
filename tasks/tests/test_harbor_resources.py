"""Cross-task resource policy and runtime receipt checks."""
import copy
from pathlib import Path
import tomllib
import unittest

from tasks._harbor.resources import GIB, LIMITS, verified, trial_failure


class HarborResourcesTest(unittest.TestCase):
    def test_both_tasks_use_same_resource_policy(self):
        for name in ("copy_trading_zeroshot", "copy_trading_modeling"):
            directory = Path(__file__).resolve().parents[1] / name / "harbor"
            conf = tomllib.loads((directory / "task.toml").read_text())
            agent = conf["environment"]
            self.assertEqual((agent["cpus"], agent["memory_mb"], agent["docker_image"]),
                             (1, 6144, "memebench-agent:local"))
            self.assertEqual(conf["verifier"]["environment_mode"], "separate")
            self.assertEqual({k:conf["verifier"]["environment"][k] for k in ("cpus","memory_mb")}, {"cpus": 1, "memory_mb": 1024})
            compose = (directory / "environment/docker-compose.yaml").read_text()
            self.assertIn("cpus: 1.0\n    mem_limit: 6g\n    memswap_limit: 6g", compose)
            self.assertIn("image: memebench-mcp:local\n    cpus: 2.0\n    mem_limit: 8g\n    memswap_limit: 8g", compose)
            self.assertEqual(conf["agent"]["timeout_sec"], 300 if name.endswith("zeroshot") else 7800)

    def test_receipt_rejects_actual_limits_outside_profile(self):
        baseline = {name: {"cpus": cpu, "memory_bytes": ram, "memory_and_swap_bytes": ram,
                           "kernel_cgroup": {"cpus": cpu, "memory_bytes": ram, "swap_bytes": 0}}
                    for name, (cpu, ram) in LIMITS.items()}
        self.assertTrue(verified(baseline))
        for service, key, value in (("main", "memory_bytes", 8 * GIB),
                                     ("mcp-server", "cpus", 1),
                                     ("main", "memory_and_swap_bytes", 12 * GIB)):
            receipt = copy.deepcopy(baseline)
            receipt[service][key] = value
            self.assertFalse(verified(receipt))
        receipt = copy.deepcopy(baseline)
        receipt["main"]["kernel_cgroup"]["swap_bytes"] = GIB
        self.assertFalse(verified(receipt))


    def test_recovered_429_keeps_one_verified_native_decision(self):
        model="gpt-6.3-astra"
        row={"exception_info":None,"verifier_result":{"rewards":{"scored_cases":1}}}
        decision={"item":64,"status":"submitted","follow":True,"synthetic":False,"submitted_at":"2026-12-25T08:10:00Z"}
        rejected={"event":"http","request":"rejected","status":429,"error_code":"other","retry_after":{"retry-after":"7"},"usage":None}
        accepted={"event":"http","request":"recovered","status":200}
        terminal={"event":"response.completed","request":"recovered","status":"completed","model":model,"usage":{"input_tokens":100}}
        entries=[rejected,accepted,terminal]
        original=copy.deepcopy((row,entries,decision))
        self.assertIsNone(trial_failure(row,entries,model,decision))
        self.assertIsNone(trial_failure(row,entries,model,{**decision,"follow":False}))
        self.assertEqual((row,entries,decision),original)  # no scoring, rewrite or duplicate submission
        self.assertIsNone(trial_failure(row,entries,model,decision))
        for bad in ([rejected],[rejected,accepted],[accepted,terminal,rejected],
                    [rejected,accepted,{**terminal,"request":"another"}],
                    [rejected,accepted,{**terminal,"event":"response.incomplete","status":"incomplete"}]):
            self.assertEqual(trial_failure(row,bad,model,decision)["provider_status"],[429])
        for no_decision in (None,{**decision,"status":"unanswered"},{**decision,"follow":None},{**decision,"synthetic":True}):
            self.assertEqual(trial_failure(row,entries,model,no_decision)["provider_status"],[429])
        self.assertEqual(trial_failure({**row,"verifier_result":{"rewards":{"scored_cases":0}}},entries,model,decision)["provider_status"],[429])
        for status in (401,403):
            self.assertEqual(trial_failure(row,[{**rejected,"status":status},accepted,terminal],model,decision)["provider_status"],[status])
        for code in ("insufficient_quota","permission_denied","billing_hard_limit_reached","subscription_sharing_usage_limit_exceeded"):
            self.assertEqual(trial_failure(row,[{**rejected,"error_code":code},accepted,terminal],model,decision)["provider_status"],[429])
        withheld={**rejected,"error_type":"usage_limit_reached","retry_after":{}}
        self.assertEqual(trial_failure(row,[withheld,accepted,terminal],model,decision)["provider_status"],[429])
        self.assertTrue(trial_failure(row,[rejected,accepted,{**terminal,"model":"gpt-6-luna"}],model,decision)["model_mismatch"])

    def test_unresolved_provider_error_and_ordinary_timeout_still_distinct(self):
        model="gpt-6.3-astra"
        timeout={"exception_info":{"exception_type":"AgentTimeoutError"},"verifier_result":{"rewards":{"scored_cases":0}}}
        self.assertIsNone(trial_failure(timeout,[],model))
        rejection={"event":"http","request":"rate","status":429}
        self.assertEqual(trial_failure(timeout,[rejection],model)["provider_status"],[429])
        error={"exception_info":{"exception_type":"RuntimeError"}}
        self.assertEqual(trial_failure(error,[],model)["error"],"RuntimeError")
        self.assertEqual(trial_failure(error,[rejection],model),{"error":"RuntimeError","provider_status":[429],"model_mismatch":False})

    def test_kernel_max_swap_requires_observed_absence_of_host_swap(self):
        baseline={name:{"cpus":cpu,"memory_bytes":ram,"memory_and_swap_bytes":ram,
                        "kernel_cgroup":{"cpus":cpu,"memory_bytes":ram,"swap_bytes":0}}
                  for name,(cpu,ram) in LIMITS.items()}
        mcp=baseline["mcp-server"]["kernel_cgroup"]
        mcp["swap_bytes"]=None
        self.assertFalse(verified(baseline))
        self.assertTrue(verified(baseline,reviewed_host_swap_total_bytes=0))
        self.assertFalse(verified(baseline,reviewed_host_swap_total_bytes=GIB))
        mcp["host_swap_total_bytes"]=0
        self.assertTrue(verified(baseline))
        self.assertIsNone(mcp["swap_bytes"]) # raw kernel max is never rewritten
        mcp["host_swap_total_bytes"]=GIB
        self.assertFalse(verified(baseline,reviewed_host_swap_total_bytes=0))
        mcp["host_swap_total_bytes"]=0
        mcp["cpus"]=3
        self.assertFalse(verified(baseline))
        mcp["cpus"]=2;mcp["memory_bytes"]=9*GIB
        self.assertFalse(verified(baseline))


if __name__ == "__main__":
    unittest.main()
