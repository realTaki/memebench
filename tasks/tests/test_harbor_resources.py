"""Cross-task resource policy and runtime receipt checks."""
import copy
from pathlib import Path
import tomllib
import unittest

from tasks._harbor.resources import GIB, LIMITS, verified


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
