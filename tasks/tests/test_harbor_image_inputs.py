"""Regression: the actual participant archive must exclude historical reports."""
import unittest
from tasks._harbor.image_inputs import participant_sources


class ParticipantSources(unittest.TestCase):
    def test_benchmark_profiles_and_executable_source_only(self):
        z = "benchmarks/copy_trading_zeroshot/pi-agent-session+GPT-6-Luna-Medium/"
        m = "benchmarks/copy_trading_modeling/codex-sdk+GPT-6-Luna-Medium/"
        source = [
            z+"config.json", z+"adapter.mjs", z+"agent/run.sh", m+"adapter.mjs",
            "tasks/copy_trading_zeroshot/agent/topics.json", "package-lock.json",
        ]
        history = [
            z+"native-local-paper-seed42-200/results.json",
            z+"native-local-paper-seed42-200/run-summary.json",
            z+"historical/results.py", z+"summary.json", z+"agent/summary.json",
            m+"baseline.json", m+"reports/analysis.mjs",
        ]
        self.assertEqual(participant_sources(source+history), source)


if __name__ == "__main__":
    unittest.main()
