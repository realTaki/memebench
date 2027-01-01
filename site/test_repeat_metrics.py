import math
import re
import statistics
import unittest
from pathlib import Path

from repeat_metrics import BLOCK, load_groups, refresh, refresh_progress
from derive_repeat_receipt import terra_z_group

ROOT=Path(__file__).resolve().parents[1]


class RepeatMetrics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page=(ROOT/"site/index.html").read_text()
        cls.groups=load_groups(ROOT)
        cls.historical=[g for g in cls.groups if not terra_z_group(g["attrs"]["repeat-group"])]
        cls.terra_z=[g for g in cls.groups if terra_z_group(g["attrs"]["repeat-group"])]

    def test_embedded_data_exactly_matches_qualified_sources(self):
        expected,groups=refresh(self.page,ROOT)
        self.assertEqual(expected,self.page)
        self.assertEqual(len(self.historical),9)
        self.assertEqual(sum(len(g["runs"]) for g in self.historical),39)
        self.assertEqual(len(groups),9+len(self.terra_z))

    def test_exact_roster_and_no_duplicate_historical_point(self):
        expected={"luna-simple-zero":4,"luna-simple-modeling":4,"luna-pi-zero":5,"luna-pi-modeling":4,
                  "luna-codex-zero":4,"luna-codex-modeling":6,"terra-simple-modeling":4,
                  "terra-pi-modeling":4,"terra-codex-modeling":4}
        self.assertEqual({g["attrs"]["repeat-group"]:len(g["runs"]) for g in self.historical},expected)
        self.assertEqual(len(re.findall(r'<article\b[^>]*\bdata-arm=',BLOCK.sub("",self.page))),24)
        self.assertEqual(len({r["job"] for g in self.groups for r in g["runs"]}),sum(len(g["runs"]) for g in self.groups))
        for g in self.groups:
            rows=g["runs"]
            self.assertEqual(sum(r["role"]=="core" for r in rows),1)
            self.assertEqual(rows[0]["repeat"],"Core")
            self.assertEqual({r["cases"] for r in rows},{200 if g["attrs"]["task"]=="ZeroShot" else 500})
            if g in self.historical:
                self.assertTrue(all(r["provider-blocks"]==0 for r in rows))
                self.assertTrue(all(r["cost"] is not None and r["time"] is not None for r in rows))
            else:
                self.assertIn(len(rows),(2,3))
                self.assertTrue(all(r["no-answers"]>=r["provider-blocks"] for r in rows))
                self.assertTrue(all("trim-cases" not in r for r in rows))
        codex=next(g for g in self.groups if g["attrs"]["repeat-group"]=="luna-codex-modeling")
        self.assertEqual([r["role"] for r in codex["runs"]],["core","q4","q4","q4","supplemental","supplemental"])
        pi=next(g for g in self.groups if g["attrs"]["repeat-group"]=="luna-pi-zero")
        self.assertEqual(pi["runs"][-1]["role"],"full-control")

    def test_progress_is_same_full_observed_groups(self):
        progress=(ROOT/"site/progress/index.html").read_text()
        self.assertEqual(refresh_progress(progress,self.groups),progress)
        self.assertEqual(progress.count('class="core-repeat-aggregate"'),len(self.groups))
        self.assertEqual(progress.count('class="core-repeat-runs"'),len(self.groups))
        self.assertNotIn('id="trim-extremes"',self.page)
        self.assertNotIn('id="sensitivity-note"',self.page)
        for g in self.groups:
            rows=g["runs"]
            self.assertEqual({r["cases"] for r in rows},{200 if g["attrs"]["task"]=="ZeroShot" else 500})
        self.assertIn('78.75/200 mean · n=4',progress)

    def test_effective_token_means_exact_complete_meter(self):
        expected={"luna-simple-zero":8842.61375,"luna-pi-zero":10001.708,
                  "luna-codex-zero":40270.8725,"luna-simple-modeling":944.903,
                  "luna-pi-modeling":2266.3235,"luna-codex-modeling":354.193,
                  "terra-simple-modeling":1534.036,"terra-pi-modeling":1094.879,
                  "terra-codex-modeling":112.169}
        for g in self.historical:
            rows=g["runs"]
            self.assertTrue(all(r["token-cache-metered"]==r["token-input"] for r in rows))
            avg=statistics.mean((r["token-input"]-r["token-cached"]+r["token-output"])/r["cases"] for r in rows)
            self.assertAlmostEqual(avg,expected[g["attrs"]["repeat-group"]],places=7)

    def test_representative_values_and_undefined_roi(self):
        simple=next(g for g in self.groups if g["attrs"]["repeat-group"]=="luna-simple-zero")["runs"]
        self.assertAlmostEqual(statistics.mean(r["copied"] for r in simple),78.75)
        self.assertAlmostEqual(statistics.mean(r["pnl"] for r in simple),9.97935894588819)
        self.assertEqual(sum(r["timeouts"] for r in simple),1)
        simple_m=next(g for g in self.groups if g["attrs"]["repeat-group"]=="luna-simple-modeling")["runs"]
        self.assertEqual(sum(r["roi"] is None for r in simple_m),1)
        self.assertEqual(sum(r["trim-roi"] is None for r in simple_m),1)
        for g in self.historical:
            for r in g["runs"]:
                self.assertEqual(r["trim-cases"],190 if r["cases"]==200 else 476)
                self.assertLessEqual(r["token-cached"],r["token-cache-metered"])
                self.assertLessEqual(r["token-cache-metered"],r["token-input"])
                self.assertTrue(math.isfinite(r["pnl"]))
        for g in self.terra_z:
            for r in g["runs"]:
                self.assertNotIn("trim-cases",r)
                if r["token-cached"] is not None:
                    self.assertLessEqual(r["token-cached"],r["token-cache-metered"])
                    self.assertLessEqual(r["token-cache-metered"],r["token-input"])
                if r["roi"] is None:self.assertEqual(r["invested"],0)
                self.assertTrue(math.isfinite(r["pnl"]))


if __name__=="__main__":
    unittest.main()
