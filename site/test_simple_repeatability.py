import html.parser
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULT = ROOT / "experiments/Q4-repeatability/simple-all-runs-descriptive.json"


class RepeatTables(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables = []
        self.current = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "table" and a.get("data-original-plot") == "q4":
            self.current = {"attrs": a, "rows": []}
        elif tag == "tr" and self.current is not None and "data-arm" in a:
            self.current["rows"].append(a)

    def handle_endtag(self, tag):
        if tag == "table" and self.current is not None:
            self.tables.append(self.current)
            self.current = None


class SimpleRepeatability(unittest.TestCase):
    def test_combined_visual_uses_all_verified_runs(self):
        p = RepeatTables()
        p.feed((ROOT / "site/progress/index.html").read_text())
        report = json.loads(RESULT.read_text())
        for mode, expected in report["tasks"].items():
            group = next(t for t in p.tables if t["rows"] and
                         t["rows"][0].get("data-task") == mode)
            self.assertEqual([r["data-arm"] for r in group["rows"]], ["r1", "r2", "r3"])
            self.assertTrue(all(r["data-status"] == "complete" for r in group["rows"]))
            joint = json.loads(group["attrs"]["data-joint"])
            self.assertEqual(joint, expected["joint"])
            self.assertEqual(sum(x["count"] for x in joint["groups"].values()), expected["cases"])
            for i, run in enumerate(("R1", "R2", "R3")):
                count = sum(v["count"] for k, v in joint["groups"].items() if k[i] == "1")
                self.assertEqual(count, expected["runs"][run]["followed"])
            self.assertTrue(all(r["provider_blocks"] == 0 for r in expected["runs"].values()))
            self.assertEqual(int(group["attrs"]["data-count"]), expected["cases"])

    def test_descriptive_not_new_formal_triplet(self):
        report = json.loads(RESULT.read_text())
        self.assertIn("Post-hoc", report["interpretation"])
        self.assertIn("timeout", report["interpretation"])
        self.assertEqual(report["tasks"]["ZeroShot"]["runs"]["R1"]["timeouts"], 1)


if __name__ == "__main__":
    unittest.main()
