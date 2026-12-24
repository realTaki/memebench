"""Offline provider-boundary tests; no provider credentials or network calls."""
import os
from pathlib import Path
import subprocess
import sys
import unittest
from types import SimpleNamespace

import anyio

ROOT = Path(__file__).resolve().parents[4]
BENCH = ROOT / "benchmarks" / "copy_trading_zeroshot"
HERE = Path(__file__).resolve().parent
TASK = ROOT / "tasks" / "copy_trading_zeroshot"
sys.path.insert(0, str(ROOT))
from tasks.copy_trading_zeroshot import synthetic_example
from tasks.copy_trading_zeroshot.agent import transport
from tasks.copy_trading_zeroshot.agent.contract import ROLE_TOOLS
from tasks.copy_trading_zeroshot.agent.prompts import OBSERVATION_MARKER
from tasks.copy_trading_zeroshot.agent.runner import run_parent
from tasks.copy_trading_zeroshot.mcp.schema import tool_specs
from tasks.copy_trading_zeroshot.runtime.launch import apply_auth_expectation

# Do not inherit real API credentials. The examples below are deliberately fake.
ENV = {k: v for k, v in os.environ.items()
       if k in ("PATH", "HOME", "LANG", "LC_ALL")}
ENV.update(PYTHON=sys.executable, PYTHONDONTWRITEBYTECODE="1")
TEST_ENV = {**ENV, "STEP5_API_KEY": "offline-fixture",
            "STEP5_BASE_URL": "https://example.invalid/v1",
            "STEP5_MODEL": "step-5"}


class ProviderBoundary(unittest.TestCase):
    def test_no_task_owned_step5_provider(self):
        self.assertFalse((TASK / "providers" / "step5").exists())
        self.assertNotIn("step-5", transport.MODEL_EFFORTS)

    def test_all_three_combinations_have_local_preflight(self):
        for harness in ("simple-agent", "pi-agent-session", "codex-sdk"):
            with self.subTest(harness=harness):
                arm = BENCH / f"{harness}+Step-5-Medium" / "run.sh"
                # --help requires no provider secret and must reach the shared task runner.
                reply = subprocess.run([str(arm), "--help"], cwd=ROOT,
                                       env=ENV, text=True, capture_output=True)
                self.assertEqual(reply.returncode, 0, reply.stderr)
                self.assertIn("--expected-auth-mode", reply.stdout)
                # Missing provider credentials must stop before dataset/queue access.
                refused = subprocess.run([str(arm)], cwd=ROOT,
                                         env=ENV, text=True, capture_output=True)
                self.assertEqual(refused.returncode, 2)
                self.assertIn("STEP5_API_KEY", refused.stderr)

    def test_provider_validation(self):
        cmd = [sys.executable, str(HERE / "preflight.py")]
        self.assertEqual(subprocess.run(cmd, env=TEST_ENV, capture_output=True).returncode, 0)
        for key, value in (("STEP5_API_KEY", "bad key"), ("STEP5_BASE_URL", "http://example.invalid"),
                           ("STEP5_BASE_URL", "https://user:password@example.invalid"),
                           ("STEP5_MODEL", "wrong-model")):
            with self.subTest(variable=key):
                self.assertEqual(subprocess.run(cmd, env={**TEST_ENV, key: value},
                                                capture_output=True).returncode, 2)

    def test_js_provider_and_consumers_resolve(self):
        # The helpers used by Pi and Codex import exactly this single provider.
        js = ("const {step5Base} = await import(process.argv[1]); "
              "if (step5Base() !== 'https://example.invalid/v1') process.exit(1);")
        subprocess.run(["node", "--input-type=module", "-e", js,
                        (HERE / "provider.mjs").as_uri()], cwd=ROOT, env=TEST_ENV, check=True)
        for name in ("pi-agent-session+GPT-6-Luna-Medium/adapter.mjs",
                     "codex-sdk+GPT-6-Luna-Medium/agent/run.mjs"):
            path = BENCH / name
            import_line = next(line for line in path.read_text().splitlines()
                               if "import {step5Base}" in line)
            self.assertEqual((path.parent / import_line.split("'")[1]).resolve(),
                             (HERE / "provider.mjs").resolve())

    def test_third_party_transport_can_run_generic_task(self):
        # In-memory role bindings exercise the real loop and portable wire
        # contract without spawning MCP subprocesses or opening a model socket.
        handles = {r: SimpleNamespace(observation={"role": r, "run_binding": "offline-case",
                                                    "user": OBSERVATION_MARKER + "{}"},
                                      tool_schemas=tool_specs(tools))
                   for r, tools in ROLE_TOOLS.items()}
        async def fake_send(body):
            self.assertEqual(body["model"], "third-party-model")
            self.assertEqual(body["reasoning"]["effort"], "custom")
            return synthetic_example.reply({"prediction": False})

        async def case():
            return await run_parent(handles, model="third-party-model", effort="custom",
                                    auth_mode="api-key", send=fake_send)
        self.assertEqual(anyio.run(case), {"prediction": False})

    def test_generic_auth_expectation(self):
        self.assertEqual(apply_auth_expectation({"status": "answered", "follow": True}, None),
                         {"status": "answered", "follow": True})
        self.assertEqual(apply_auth_expectation({"status": "timeout", "follow": False}, "api_key"),
                         {"status": "timeout", "follow": False, "auth_mode": "api_key"})
        self.assertEqual(apply_auth_expectation({"status": "answered", "follow": True,
                                                 "auth_mode": "subscription_oauth"}, "api_key"),
                         {"status": "error", "follow": None, "reason": "auth_mode_mismatch",
                          "auth_mode": "api_key"})


if __name__ == "__main__":
    unittest.main()
