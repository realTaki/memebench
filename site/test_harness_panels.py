import hashlib
import html.parser
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / "site/progress/index.html"
VOID = {"area","base","br","col","embed","hr","img","input","link","meta","param","source","track","wbr"}


class Panels(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack = []
        self.tables = []
        self.table = None
        self.row = None
        self.cell = None
        self.radios = []
        self.secondary = {}

    def context(self):
        values = {}
        for _, a in self.stack:
            for key in ("data-harness-panel","data-progress-task"):
                if key in a: values[key] = a[key]
        values["section"] = next((a.get("id") for t,a in reversed(self.stack) if t=="section"),None)
        return values

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag not in VOID:self.stack.append((tag,a))
        if tag=="input" and a.get("name","").endswith("-harness"):
            self.radios.append(a)
        elif tag=="table":
            self.table={"attrs":a,"context":self.context(),"rows":[]}
        elif tag=="tr" and self.table is not None and "data-arm" in a:
            self.row={"attrs":a,"cells":[]}
        elif tag in ("td","th") and self.row is not None:
            self.cell=""
        elif a.get("id") in ("q4-prospective-pnl-waterfall","terra-solo"):
            self.secondary[a["id"]]=self.context()

    def handle_data(self,data):
        if self.cell is not None:self.cell+=data

    def handle_endtag(self,tag):
        if tag in ("td","th") and self.row is not None and self.cell is not None:
            self.row["cells"].append(self.cell.strip()); self.cell=None
        elif tag=="tr" and self.row is not None and self.table is not None:
            self.table["rows"].append(self.row);self.row=None
        elif tag=="table" and self.table is not None:
            self.tables.append(self.table);self.table=None
        for i in range(len(self.stack)-1,-1,-1):
            if self.stack[i][0]==tag:
                self.stack=self.stack[:i];break


def read(path):
    return json.loads((ROOT/path).read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def money(s):
    return float(s.replace("$","").replace(",","").replace("−","-").replace("+",""))


class HarnessPanels(unittest.TestCase):
    def setUp(self):
        self.p=Panels();self.p.feed(HTML.read_text())

    def test_independent_switches(self):
        for q in ("q1","q3","q4"):
            rs=[r for r in self.p.radios if r["name"]==q+"-harness"]
            self.assertEqual([r["id"] for r in rs],[f"{q}-harness-{x}" for x in ("simple","pi","codex")])
            self.assertEqual([r["id"] for r in rs if "checked" in r],[q+"-harness-simple"])
        self.assertEqual(self.p.secondary["q4-prospective-pnl-waterfall"]["data-harness-panel"],"simple")
        self.assertEqual(self.p.secondary["q4-prospective-pnl-waterfall"]["data-progress-task"],"ZeroShot")
        self.assertEqual(self.p.secondary["terra-solo"]["data-harness-panel"],"simple")
        self.assertEqual(self.p.secondary["terra-solo"]["data-progress-task"],"Modeling")

    def test_q1_pending_and_original(self):
        plan=read("experiments/Q1-mcp-ablation/luna-pi-codex-extension-plan.json")
        self.assertEqual(len(plan["slots"]),20)
        self.assertTrue(all(x["state"]=="queued_no_model_inference" for x in plan["slots"]))
        for harness in ("simple","pi","codex"):
            for mode in ("ZeroShot","Modeling"):
                tables=[t for t in self.p.tables if t["context"].get("section")=="q1"
                        and t["context"].get("data-harness-panel")==harness
                        and t["context"].get("data-progress-task")==mode]
                self.assertEqual(len(tables),1)
                rows=tables[0]["rows"]
                self.assertEqual([r["attrs"]["data-arm"] for r in rows],["full","no-name-symbol","no-comments","no-derived-finance","no-basic-metadata"])
                self.assertTrue(all(r["attrs"]["data-status"]==("complete" if harness=="simple" else "pending") for r in rows))

    def test_q3_24_actual_core_rows(self):
        result=read("experiments/Q3-model-comparison/full-core-harness-panels.json")
        tables=[t for t in self.p.tables if "data-q3-core" in t["attrs"]]
        self.assertEqual(len(tables),6)
        seen=set()
        for t in tables:
            h=t["attrs"]["data-q3-core"].capitalize();mode=t["context"]["data-progress-task"];n=int(t["attrs"]["data-count"])
            self.assertEqual(t["context"]["data-harness-panel"],h.lower())
            self.assertEqual([r["attrs"]["data-arm"] for r in t["rows"]],["luna","terra","sol","astra"])
            for row in t["rows"]:
                a=row["attrs"];m=a["data-arm"].capitalize();x=result["groups"][h][mode][m]
                report=ROOT/x["report"];self.assertEqual(sha(report),x["report_sha256"])
                self.assertEqual(a["data-report-sha"],x["report_sha256"]);self.assertEqual(a["data-job"],x["job"])
                metrics=json.loads(report.read_text())["metrics"]
                self.assertEqual(metrics,x["metrics"])
                self.assertEqual(metrics["scored_cases"],n)
                self.assertEqual(int(row["cells"][1].split()[0]),metrics["followed_cases"])
                self.assertAlmostEqual(money(row["cells"][2]),metrics["gross_buy_usd"],delta=.006)
                self.assertAlmostEqual(money(row["cells"][3]),metrics["realized_pnl_usd"],delta=.006)
                seen.add((h,mode,m))
        self.assertEqual(len(seen),24)
        self.assertEqual(result["groups"]["Simple"]["Modeling"]["Terra"]["reviewed_completion"]["original_harbor_status"],"STOP")

    def test_q4_luna_joint_and_terra_separate(self):
        docs={
          ("Simple","ZeroShot"):read("experiments/Q4-repeatability/simple-all-runs-descriptive.json")["tasks"]["ZeroShot"]["all_three_agreement_count"],
          ("Simple","Modeling"):read("experiments/Q4-repeatability/simple-all-runs-descriptive.json")["tasks"]["Modeling"]["all_three_agreement_count"],
          ("Pi","ZeroShot"):read("experiments/Q4-repeatability/pi-zero-triplet.json")["three_way_scored_action"]["agreement"],
          ("Pi","Modeling"):read("experiments/Q4-repeatability/pi-modeling-triplet.json")["three_way_scored_action"]["agreement"],
          ("Codex","ZeroShot"):read("experiments/Q4-repeatability/codex-zero-strict-triplet.json")["three_way_scored_action"]["agreement"],
          ("Codex","Modeling"):read("experiments/Q4-repeatability/codex-modeling-strict-triplet.json")["three_way_scored_action"]["agreement"],
        }
        tables=[t for t in self.p.tables if t["attrs"].get("data-original-plot")=="q4"]
        self.assertEqual(len(tables),7)
        seen=set()
        for t in tables:
            h=t["context"]["data-harness-panel"].capitalize();mode=t["context"]["data-progress-task"]
            joint=json.loads(t["attrs"]["data-joint"]);g=joint["groups"]
            self.assertEqual(sum(v["count"] for v in g.values()),int(t["attrs"].get("data-count",200 if mode=="ZeroShot" else 500)))
            agree=g.get("000",{"count":0})["count"]+g.get("111",{"count":0})["count"]
            if agree==466:
                self.assertEqual((h,mode),("Simple","Modeling"));continue
            self.assertEqual(agree,docs[h,mode]);seen.add((h,mode))
        self.assertEqual(seen,set(docs))

    def test_chronology_only_aggregates(self):
        d=read("experiments/Q4-repeatability/chronological-persistence.json")
        self.assertEqual(len(d["cohorts"]),7);self.assertEqual(d["permutations"],1000)
        for row in d["cohorts"]:
            hist=row["observed"]["disagreement_run_length_histogram"]
            self.assertEqual(sum(int(k)*v for k,v in hist.items()),row["disagreement"])
            self.assertEqual(row["agreement"]+row["disagreement"],row["cases"])
            self.assertEqual(row["source_report_sha256"],sha(ROOT/"experiments/Q4-repeatability"/row["source_report"]))


if __name__=="__main__":
    unittest.main()
