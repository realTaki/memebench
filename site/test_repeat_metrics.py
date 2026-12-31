import math
import re
import statistics
import unittest
from pathlib import Path

from repeat_metrics import BLOCK, load_groups, refresh

ROOT = Path(__file__).resolve().parents[1]


class RepeatMetrics(unittest.TestCase):
    def setUp(self):
        self.page = (ROOT / "site/index.html").read_text()
        self.groups = load_groups(ROOT)

    def test_embedded_data_exactly_matches_qualified_sources(self):
        expected, groups = refresh(self.page, ROOT)
        self.assertEqual(expected, self.page)
        self.assertEqual(len(groups), 7)
        self.assertEqual(sum(len(g["runs"]) for g in groups), 21)

    def test_strict_separation_and_no_primary_or_unqualified_pooling(self):
        ids = {g["attrs"]["repeat-group"] for g in self.groups}
        self.assertEqual(ids, {"luna-pi-zero", "luna-codex-zero", "luna-pi-modeling", "luna-codex-modeling",
                              "terra-simple-modeling", "terra-pi-modeling", "terra-codex-modeling"})
        ranked = BLOCK.sub("", self.page)
        self.assertEqual(len(re.findall(r'<article\b[^>]*\bdata-arm=', ranked)), 24)
        self.assertEqual(len({r["job"] for g in self.groups for r in g["runs"]}), 21)
        for g in self.groups:
            rows = g["runs"]
            self.assertEqual([r["repeat"] for r in rows], ["R1", "R2", "R3"])
            self.assertEqual({r["cases"] for r in rows}, {200 if g["attrs"]["task"] == "ZeroShot" else 500})
            self.assertTrue(all("Q4-repeatability/" in r["source"] for r in rows))
            self.assertTrue(all("unqualified" not in r["source"] for r in rows))
            if g["attrs"]["model"] == "GPT-6 Luna":
                self.assertIn("strict paired", g["attrs"]["condition"])
                self.assertTrue(all(r["cost"] is not None for r in rows))
            else:
                self.assertIn("prospective solo", g["attrs"]["condition"])
                self.assertTrue(all(r["cost"] is None for r in rows))

    def test_exact_actual_pair_and_mean(self):
        group = next(g for g in self.groups if g["attrs"]["repeat-group"] == "terra-codex-modeling")
        runs = group["runs"]
        self.assertAlmostEqual((runs[0]["token-input"] + runs[0]["token-output"])/500, 21626.43)
        self.assertAlmostEqual(runs[0]["pnl"], 76.24638903278436)
        self.assertAlmostEqual(statistics.mean(r["pnl"] for r in runs), 77.48037850057948)
        for g in self.groups:
            for r in g["runs"]:
                self.assertLessEqual(r["token-cached"], r["token-cache-metered"])
                self.assertLessEqual(r["token-cache-metered"], r["token-input"])
                self.assertTrue(math.isfinite(r["pnl"]))


if __name__ == "__main__":
    unittest.main()
