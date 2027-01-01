import hashlib
import html.parser
import json
import statistics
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
        self.primary_children = {}

    def context(self):
        values = {}
        for _, a in self.stack:
            for key in ("data-harness-panel","data-round-panel","data-progress-task"):
                if key in a: values[key] = a[key]
        values["section"] = next((a.get("id") for t,a in reversed(self.stack) if t=="section"),None)
        return values

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if len(self.stack) >= 2:
            parent, panel = self.stack[-1][1], self.stack[-2][1]
            owner = panel.get("data-harness-panel",panel.get("data-round-panel"))
            if "data-progress-task" in parent and owner:
                key=(self.context()["section"],owner,parent["data-progress-task"])
                self.primary_children.setdefault(key,[]).append(tag)
        if tag not in VOID:self.stack.append((tag,a))
        if tag=="input" and a.get("name","").endswith("-harness"):
            self.radios.append(a)
        elif tag=="table":
            self.table={"attrs":a,"context":self.context(),"rows":[]}
        elif tag=="tr" and self.table is not None and "data-arm" in a:
            self.row={"attrs":a,"cells":[]}
        elif tag in ("td","th") and self.row is not None:
            self.cell=""
        elif a.get("id") in ("q4-prospective-pnl-waterfall","terra-solo","codex-five-complete"):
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
        results=read("experiments/Q1-mcp-ablation/luna-pi-codex-extension-results.json")
        self.assertEqual(results["planned_slots"],len(plan["slots"]))
        self.assertEqual(results["verified_completed_slots"],len(results["runs"]))
        amendment=read("experiments/Q1-mcp-ablation/luna-pi-codex-reuse-amendment.json")
        self.assertEqual(amendment["original_plan_sha256"],sha(ROOT/"experiments/Q1-mcp-ablation/luna-pi-codex-extension-plan.json"))
        self.assertEqual(amendment["reused_controls"],results["reused_controls"])
        self.assertEqual(amendment["fresh_runs_target"],17)
        self.assertEqual(results["verified_covered_slots"],len(results["runs"])+len(results["reused_controls"]))

        self.assertTrue(set(results["runs"])<={x["slot"] for x in plan["slots"]})
        for harness in ("simple","pi","codex"):
            for mode in ("ZeroShot","Modeling"):
                tables=[t for t in self.p.tables if t["context"].get("section")=="q1"
                        and t["context"].get("data-harness-panel")==harness
                        and t["context"].get("data-progress-task")==mode]
                self.assertEqual(len(tables),1)
                rows=tables[0]["rows"]
                self.assertEqual([r["attrs"]["data-arm"] for r in rows],["full","no-name-symbol","no-comments","no-derived-finance","no-basic-metadata"])
                for row in rows:
                    attrs=row["attrs"]
                    if harness=="simple":
                        self.assertEqual(attrs["data-status"],"complete")
                        continue
                    slot=f'{harness}-{mode.lower()}-{attrs["data-arm"]}'
                    actual=results["runs"].get(slot) or results["reused_controls"].get(slot)
                    if actual is None:
                        self.assertEqual(attrs["data-status"],"pending")
                        continue
                    self.assertEqual(attrs["data-status"],"complete")
                    self.assertEqual(attrs["data-job"],actual["job"])
                    self.assertEqual(actual["metrics"]["scored_cases"],200 if mode=="ZeroShot" else 500)
                    self.assertEqual(int(row["cells"][1].split()[0]),actual["metrics"]["followed_cases"])
                    self.assertAlmostEqual(money(row["cells"][3]),actual["metrics"]["realized_pnl_usd"],delta=.006)
                    self.assertEqual(int(attrs["data-evidence-use-count"]),actual["delivery_exposure"]["market_history_delivered_cases"])
                    if attrs["data-arm"]!="full":
                        paired=actual["matched_full_control"]["paired"]
                        self.assertEqual(int(attrs["data-follow-to-skip"]),paired["follow_to_skip"])
                        self.assertEqual(int(attrs["data-skip-to-follow"]),paired["skip_to_follow"])
                        self.assertEqual(paired["changed_decisions"],paired["follow_to_skip"]+paired["skip_to_follow"])
                    if slot in results["reused_controls"]:
                        self.assertEqual(attrs["data-reused-control"],"historical")
                        self.assertEqual(attrs["data-report-sha"],actual["source_report_sha256"])
                        self.assertEqual(sha(ROOT/actual["source_report"]),actual["source_report_sha256"])
                    else:
                        self.assertEqual(attrs["data-report-sha"],sha(ROOT/"experiments/Q1-mcp-ablation/luna-pi-codex-extension-results.json"))


                self.assertEqual(rows[0]["cells"][0],"Full evidence")
                if harness=="simple":
                    n=200 if mode=="ZeroShot" else 500
                    baseline=int(rows[0]["cells"][1].split()[0])
                    expected=[200]*5 if mode=="ZeroShot" else [3,480,500,5,4]
                    self.assertEqual([int(r["attrs"]["data-evidence-use-count"]) for r in rows],expected)
                    for row in rows[1:]:
                        a=row["attrs"];lost=int(a["data-follow-to-skip"]);added=int(a["data-skip-to-follow"])
                        self.assertTrue(0<=lost<=baseline and 0<=added<=n-baseline)
                        self.assertEqual(int(row["cells"][1].split()[0]),baseline-lost+added)

    def test_q1_coverage_header_and_finance_read_scope(self):
        html=HTML.read_text()
        for mode,label in (("ZeroShot","ZeroShot"),("Modeling","Modeling 500")):
            tables=[t for t in self.p.tables if t["context"].get("section")=="q1" and t["context"].get("data-progress-task")==mode]
            covered=sum(r["attrs"]["data-status"]=="complete" for t in tables for r in t["rows"])
            self.assertIn(f'<span data-progress-task="{mode}">{label} · {covered}/15 verified</span>',html)
        d=read("experiments/Q1-mcp-ablation/luna-pi-codex-extension-results.json")
        r=d["runs"]["pi-zeroshot-no-derived-finance"]
        self.assertEqual(r["delivery_exposure"]["case_counts"]["any_whole_family_withheld_cases"],200)
        self.assertEqual(r["delivery_exposure"]["withheld_contract_failures"],0)
        self.assertEqual(r["delivery_exposure"]["partial_contract_failures"],0)
        self.assertIn(f'data-job="{r["job"]}" data-read-limited="true"',html)
        self.assertEqual(r["paired_raw_history_delivery"]["raw_history_delivered_cases"]["mask"],182)
        self.assertEqual(r["paired_raw_history_delivery"]["raw_history_delivered_cases"]["full"],87)
        basic=d["runs"]["pi-zeroshot-no-basic-metadata"]
        self.assertEqual(basic["delivery_exposure"]["case_counts"].get("initial_lifecycle_key_cases",0),0)
        self.assertEqual(basic["delivery_exposure"]["case_counts"].get("any_direct_tool_lifecycle_cases",0),0)
        self.assertEqual(basic["full_control_basic_metadata_exposure"]["case_counts"]["initial_lifecycle_key_cases"],200)
        self.assertEqual(basic["delivery_exposure"]["case_counts"]["initial_identity_nonnull_cases"],200)
        self.assertEqual(basic["delivery_exposure"]["candlestick_scope_counts"]["overview_delivered"],2)
        self.assertEqual(basic["delivery_exposure"]["candlestick_scope_counts"].get("overview_with_overview_timing_fields",0),0)
        self.assertEqual(basic["delivery_exposure"]["contract_violations"],0)
        if "pi-modeling-no-name-symbol" in d["runs"]:
            mod=d["runs"]["pi-modeling-no-name-symbol"]
            self.assertEqual(mod["delivery_exposure"]["case_counts"]["signal_identity_both_null_cases"],500)
            self.assertEqual(mod["full_control_identity_and_history_exposure"]["case_counts"]["signal_identity_positive_cases"],500)
            self.assertEqual(mod["paired_live_delivery"]["market_history_delivered_cases"]["full"],302)
            self.assertEqual(mod["paired_live_delivery"]["market_history_delivered_cases"]["mask"],498)
            self.assertEqual(mod["matched_full_control"]["source_report_sha256"],d["reused_controls"]["pi-modeling-full"]["source_report_sha256"])

    def test_pi_modeling_comments_actual_exposure_scope(self):
        d=read("experiments/Q1-mcp-ablation/luna-pi-codex-extension-results.json")
        r=d["runs"]["pi-modeling-no-comments"]
        self.assertEqual(r["metrics"]["followed_cases"],1)
        self.assertEqual(r["actual_source_evidence"]["same_current_signal_values_cases"],500)
        self.assertEqual(r["actual_source_evidence"]["native_boolean_submissions_exact"],500)
        self.assertEqual(r["actual_source_evidence"]["direct_comment_requests_both_arms"],0)
        self.assertEqual(r["actual_source_evidence"]["direct_comment_delivered_both_arms"],0)
        pair=r["paired_live_delivery"]["market_history_delivered_cases"]
        self.assertEqual((pair["full"],pair["mask"],pair["both"],pair["full_only"],pair["neither"]),(302,7,7,295,198))
        paired=r["matched_full_control"]["paired"]
        self.assertEqual((paired["both_follow"],paired["both_skip"],paired["follow_to_skip"],paired["skip_to_follow"]),(0,405,94,1))
        self.assertEqual(r["matched_full_control"]["source_report_sha256"],d["reused_controls"]["pi-modeling-full"]["source_report_sha256"])

    def test_pi_modeling_finance_actual_exposure_scope(self):
        d=read("experiments/Q1-mcp-ablation/luna-pi-codex-extension-results.json")
        r=d["runs"]["pi-modeling-no-derived-finance"]
        self.assertEqual(r["metrics"]["followed_cases"],14)
        ev=r["actual_source_evidence"]
        self.assertEqual((ev["same_current_signal_values_cases"],ev["native_boolean_submissions_exact"]),(500,500))
        self.assertEqual((ev["full_whole_finance_requests"],ev["mask_whole_finance_requests"],ev["mask_whole_finance_withheld"]),(0,1,1))
        self.assertEqual((ev["full_summary_excluded_positive_cases"],ev["mask_summary_excluded_positive_cases"],ev["mask_summary_allowed_keys"]),(302,0,6))
        pair=r["paired_live_delivery"]["market_history_delivered_cases"]
        self.assertEqual((pair["full"],pair["mask"],pair["both"],pair["full_only"],pair["mask_only"],pair["neither"]),(302,45,44,258,1,197))
        paired=r["matched_full_control"]["paired"]
        self.assertEqual((paired["both_follow"],paired["both_skip"],paired["follow_to_skip"],paired["skip_to_follow"]),(5,397,89,9))
        self.assertEqual(r["matched_full_control"]["source_report_sha256"],d["reused_controls"]["pi-modeling-full"]["source_report_sha256"])

    def test_pi_modeling_basic_actual_exposure_scope(self):
        d=read("experiments/Q1-mcp-ablation/luna-pi-codex-extension-results.json")
        r=d["runs"]["pi-modeling-no-basic-metadata"]
        self.assertEqual(r["metrics"]["followed_cases"],1)
        ev=r["actual_source_evidence"]
        self.assertEqual((ev["same_retained_current_signal_values_after_lifecycle_mask_cases"],ev["native_boolean_submissions_exact"]),(500,500))
        self.assertEqual((ev["full_signal_lifecycle_positive_cases"],ev["mask_signal_lifecycle_key_cases"]),(500,0))
        self.assertEqual((ev["full_market_summary_lifecycle_key_cases"],ev["mask_market_summary_lifecycle_key_cases"],ev["rejected_live_submit_calls"]),(302,0,1))
        pair=r["paired_live_delivery"]["market_history_delivered_cases"]
        self.assertEqual((pair["full"],pair["mask"],pair["both"],pair["full_only"],pair["neither"]),(302,3,3,299,198))
        paired=r["matched_full_control"]["paired"]
        self.assertEqual((paired["both_follow"],paired["both_skip"],paired["follow_to_skip"],paired["skip_to_follow"]),(0,405,94,1))
        self.assertEqual(r["matched_full_control"]["source_report_sha256"],d["reused_controls"]["pi-modeling-full"]["source_report_sha256"])

    def test_codex_zeroshot_name_actual_exposure_scope(self):
        d=read("experiments/Q1-mcp-ablation/luna-pi-codex-extension-results.json")
        r=d["runs"]["codex-zeroshot-no-name-symbol"]
        self.assertEqual(r["metrics"]["followed_cases"],79)
        self.assertEqual(r["same_initial_retained_values_cases"],200)
        self.assertEqual(r["delivery_exposure"]["case_counts"]["initial_identity_both_null_cases"],200)
        self.assertEqual(r["delivery_exposure"]["case_counts"]["metadata_identity_null_cases"],176)
        self.assertEqual(r["full_control_direct_identity_exposure"]["case_counts"]["metadata_identity_positive_cases"],60)
        self.assertEqual(r["full_control_direct_identity_exposure"]["case_counts"]["initial_identity_positive_cases"],200)
        self.assertEqual(r["full_control_direct_identity_exposure"]["selected_case_sources"],{"copy_trading_zeroshot-a0f3aee09547":117,"copy_trading_zeroshot-326cf2b206ce":83})
        paired=r["matched_full_control"]["paired"]
        self.assertEqual((paired["both_follow"],paired["both_skip"],paired["follow_to_skip"],paired["skip_to_follow"]),(56,92,29,23))
        self.assertEqual(r["matched_full_control"]["source_report_sha256"],d["reused_controls"]["codex-zeroshot-full"]["source_report_sha256"])
        self.assertIsNone(r["returned_model"])

    def test_codex_zeroshot_comments_exposure_and_paired_decisions(self):
        r=read("experiments/Q1-mcp-ablation/luna-pi-codex-extension-results.json")["runs"]["codex-zeroshot-no-comments"]
        self.assertEqual(r["metrics"]["followed_cases"],82)
        self.assertEqual(r["same_initial_retained_values_cases"],200)
        self.assertEqual(r["delivery_exposure"]["case_counts"].get("positive_reply_data_cases",0),0)
        self.assertEqual(r["full_control_reply_exposure"]["case_counts"]["positive_reply_data_cases"],122)
        self.assertEqual(r["delivery_exposure"]["case_counts"]["direct_comment_unavailable_cases"],160)
        p=r["matched_full_control"]["paired"]
        self.assertEqual((p["both_follow"],p["both_skip"],p["follow_to_skip"],p["skip_to_follow"]),(61,94,24,21))
        self.assertEqual(r["provider_usage"]["native_turns_requested"],r["provider_usage"]["native_turns_completed"])

    def test_codex_zeroshot_finance_exposure_and_paired_decisions(self):
        r=read("experiments/Q1-mcp-ablation/luna-pi-codex-extension-results.json")["runs"]["codex-zeroshot-no-derived-finance"]
        self.assertEqual(r["metrics"]["followed_cases"],47)
        self.assertEqual(r["same_initial_retained_values_cases"],200)
        self.assertTrue(all(r["delivery_exposure"]["case_counts"].get(t+"_delivered_cases",0)==0 for t in ("token_ohlcv","token_candlestick_chart","wallet_rolling_returns","wallet_closed_projects","wallet_open_positions")))
        self.assertEqual(r["full_control_finance_exposure"]["case_counts"].get("whole_finance_requested_cases",0),200)
        self.assertEqual(r["delivery_exposure"]["case_counts"]["whole_finance_unavailable_cases"],200)
        p=r["matched_full_control"]["paired"]
        self.assertEqual((p["both_follow"],p["both_skip"],p["follow_to_skip"],p["skip_to_follow"]),(32,100,53,15))
        self.assertEqual(r["provider_usage"]["native_turns_requested"],r["provider_usage"]["native_turns_completed"])

    def test_codex_modeling_name_exposure_and_paired_decisions(self):
        r=read("experiments/Q1-mcp-ablation/luna-pi-codex-extension-results.json")["runs"]["codex-modeling-no-name-symbol"]
        self.assertEqual(r["metrics"]["followed_cases"],236)
        self.assertEqual(r["same_initial_retained_values_cases"],500)
        self.assertEqual(r["delivery_exposure"]["case_counts"]["signal_identity_both_null_cases"],500)
        self.assertEqual(r["delivery_exposure"]["native_boolean_submit_ledger_exact"],500)
        self.assertEqual(r["delivery_exposure"]["projection_violations"],0)
        p=r["matched_full_control"]["paired"]
        self.assertEqual((p["both_follow"],p["both_skip"],p["follow_to_skip"],p["skip_to_follow"]),(121,239,25,115))
        self.assertEqual(r["provider_usage"]["native_turns_requested"],r["provider_usage"]["native_turns_completed"])

    def test_codex_modeling_comments_verified_native_decisions(self):
        d=read("experiments/Q1-mcp-ablation/luna-pi-codex-extension-results.json")
        r=d["runs"]["codex-modeling-no-comments"]
        self.assertEqual(r["metrics"]["followed_cases"],79)
        self.assertEqual(r["same_initial_retained_values_cases"],500)
        p=r["matched_full_control"]["paired"]
        self.assertEqual((p["both_follow"],p["both_skip"],p["follow_to_skip"],p["skip_to_follow"]),(46,321,100,33))
        self.assertEqual(r["delivery_exposure"]["direct_comment_delivered_events"],0)
        self.assertEqual(sum(r["delivery_exposure"]["direct_comment_requests_by_phase"].values()),0)
        self.assertEqual(r["delivery_exposure"]["native_boolean_submit_ledger_exact"],500)

    def test_codex_zeroshot_basic_verified_native_decisions(self):
        d=read("experiments/Q1-mcp-ablation/luna-pi-codex-extension-results.json")
        r=d["runs"]["codex-zeroshot-no-basic-metadata"]
        self.assertEqual(r["metrics"]["followed_cases"],82)
        self.assertEqual(r["same_initial_retained_values_cases"],200)
        p=r["matched_full_control"]["paired"]
        self.assertEqual((p["both_follow"],p["both_skip"],p["follow_to_skip"],p["skip_to_follow"]),(57,90,28,25))
        self.assertEqual(r["delivery_exposure"]["case_counts"].get("initial_lifecycle_key_cases",0),0)
        self.assertEqual(r["delivery_exposure"]["case_counts"].get("any_direct_tool_lifecycle_cases",0),0)
        self.assertEqual(r["status_counts"]["timeout"],1)
        self.assertEqual(len(r["genuine_native_deadline_cases"]),1)
        self.assertEqual(len(d["codex_zeroshot_decision_tests"]["results"]),4)

    def test_codex_modeling_basic_terminal(self):
        d=read("experiments/Q1-mcp-ablation/luna-pi-codex-extension-results.json")
        r=d["runs"]["codex-modeling-no-basic-metadata"]
        self.assertEqual(r["metrics"]["followed_cases"],226)
        self.assertEqual(r["same_initial_retained_values_cases"],500)
        self.assertEqual(r["delivery_exposure"]["native_boolean_submit_ledger_exact"],500)
        self.assertEqual(r["delivery_exposure"]["projection_violations"],0)
        p=r["matched_full_control"]["paired"]
        self.assertEqual((p["both_follow"],p["both_skip"],p["follow_to_skip"],p["skip_to_follow"]),(121,249,25,105))

    def test_codex_modeling_finance_terminal(self):
        d=read("experiments/Q1-mcp-ablation/luna-pi-codex-extension-results.json")
        r=d["runs"]["codex-modeling-no-derived-finance"]
        self.assertEqual(r["metrics"]["followed_cases"],279)
        self.assertEqual(r["same_initial_retained_values_cases"],500)
        self.assertEqual(r["delivery_exposure"]["native_boolean_submit_ledger_exact"],500)
        self.assertEqual(r["delivery_exposure"]["projection_violations"],0)
        p=r["matched_full_control"]["paired"]
        self.assertEqual((p["both_follow"],p["both_skip"],p["follow_to_skip"],p["skip_to_follow"]),(119,194,27,160))

    def test_primary_content_before_interpretation(self):
        for q in ("q1","q2","q3","q4"):
            for panel in (("r1","r2","r3") if q=="q2" else ("simple","pi","codex")):
                for mode in ("ZeroShot","Modeling"):
                    children=self.p.primary_children[q,panel,mode]
                    self.assertEqual(children[:2] if q=="q4" else children[:1],
                                     ["h3","table"] if q=="q4" else ["table"])

    def test_q2_existing_repeat_rounds_and_earlier_core(self):
        d=read("experiments/Q2-harness-comparison/repeat-harness-panels.json")
        tables=[t for t in self.p.tables if "data-q2-round" in t["attrs"]]
        self.assertEqual(len(tables),6)
        seen=set()
        for t in tables:
            mode=t["context"]["data-progress-task"]
            n=d["tasks"][mode]["cases"]
            r=t["attrs"]["data-q2-round"]
            self.assertEqual(t["context"]["data-round-panel"],r)
            actual=d["tasks"][mode]["rounds"][r.upper()]
            self.assertEqual(json.loads(t["attrs"]["data-joint"]),actual["joint"])
            self.assertEqual(sum(x["count"] for x in actual["joint"]["groups"].values()),n)
            self.assertEqual([row["attrs"]["data-arm"] for row in t["rows"]],["simple","pi","codex"])
            for row in t["rows"]:
                h=row["attrs"]["data-arm"].capitalize()
                x=actual["runs"][h]
                self.assertEqual(row["attrs"]["data-job"],x["job"])
                self.assertEqual(sha(ROOT/x["source_report"]),x["source_report_sha256"])
                self.assertEqual(row["attrs"]["data-report-sha"],x["source_report_sha256"])
                source=read(x["source_report"])
                if x["source_run_key"]:
                    source=source["runs"][x["source_run_key"]]
                self.assertEqual(source["metrics"],x["metrics"])
                self.assertEqual(row["attrs"]["data-policy"],"original" if x["provider_policy"]=="original" else "updated")
                self.assertEqual(int(row["cells"][1].split()[0]),x["metrics"]["followed_cases"])
                self.assertAlmostEqual(money(row["cells"][3]),x["metrics"]["realized_pnl_usd"],delta=.006)
                seen.add(x["job"])
        self.assertEqual(len(seen),18)
        historic=[t for t in self.p.tables if t["attrs"].get("data-original-plot")=="q2" and "data-q2-round" not in t["attrs"]]
        self.assertEqual(len(historic),2)
        self.assertEqual([[int(row["cells"][1].split()[0]) for row in t["rows"]] for t in historic],
                         [[81,103,85],[1,94,146]])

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
        tables=[t for t in self.p.tables if t["attrs"].get("data-original-plot")=="q4"
                and not t["attrs"].get("data-terra-solo-harness")]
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

    def test_codex_five_complete_supplement_is_separate(self):
        audit=read("experiments/execution-reuse-audit-20261230.json")
        d=audit["codex_modeling_five_complete_descriptive"]
        self.assertEqual(self.p.secondary["codex-five-complete"],
                         {"section":"q4","data-harness-panel":"codex","data-progress-task":"Modeling"})
        self.assertEqual(len(d["results"]),5)
        self.assertEqual([r["scope"] for r in d["results"]],["formal_primary"]*3+["historical_complete_not_strict_qualified"]*2)
        for r in d["results"]:
            self.assertEqual(sha(ROOT/r["source_report"]),r["source_report_sha256"])
            raw=read(r["source_report"])
            self.assertEqual(raw["job_id"],r["job"])
            self.assertEqual(raw["metrics"],r["metrics"])
            self.assertEqual(raw["metrics"]["scored_cases"],d["cases"])
        primary=read("experiments/Q4-repeatability/codex-modeling-strict-triplet.json")
        self.assertEqual(d["formal_three_all_agree"],primary["three_way_scored_action"]["agreement"])
        self.assertEqual(d["formal_three_all_agree"],268)
        self.assertEqual(d["supplemental_five_all_agree"],214)
        self.assertLessEqual(d["supplemental_five_all_agree"],d["formal_three_all_agree"])
        self.assertAlmostEqual(d["supplemental_five_agreement_pct"],100*214/d["cases"])
        self.assertEqual(len(d["pairs"]),10)
        self.assertEqual(len({frozenset((p["first"],p["second"])) for p in d["pairs"]}),10)
        for p in d["pairs"]:
            self.assertAlmostEqual(p["agreement_pct"],100*p["agreement_count"]/d["cases"])
        self.assertAlmostEqual(d["supplemental_mean_pair_agreement_pct"],statistics.mean(p["agreement_pct"] for p in d["pairs"]))
        pnl=[r["metrics"]["realized_pnl_usd"] for r in d["results"]]
        self.assertAlmostEqual(d["supplemental_net_pnl_mean_usd"],statistics.mean(pnl))
        self.assertAlmostEqual(d["supplemental_net_pnl_population_sd_usd"],statistics.pstdev(pnl))
        supplemental=HTML.read_text().split('id="codex-five-complete">',1)[1].split("</details>",1)[0]
        for literal in ("214/500 (42.8%)","70.68%","+$64.92","$14.33","Formal primary triplet unchanged"):
            self.assertIn(literal,supplemental)
        self.assertEqual(audit["current_effective"]["groups"],62)
        self.assertEqual(sum(audit["current_effective"]["category_mode_counts"].values()),62)
        self.assertEqual(sum(audit["current_canonical_plan_registry"]["counts"].values()),205)
        self.assertEqual(audit["reuse_guard"]["planned_scoring_cases_avoided"],1200)

    def test_terra_new_partial_results_only(self):
        d=read("experiments/Q4-repeatability/terra-pi-codex-modeling-solo-results.json")
        self.assertEqual(d["planned_slots"],6)
        self.assertEqual(d["verified_completed_slots"],sum(len(v) for v in d["runs"].values()))
        tables=[t for t in self.p.tables if "data-terra-solo-harness" in t["attrs"]]
        for h,runs in d["runs"].items():
            eligible=[t for t in tables if t["attrs"]["data-terra-solo-harness"]==h.lower()]
            self.assertEqual(len(eligible),int(bool(runs)))
            if not runs: continue
            t=eligible[0]
            self.assertEqual(t["context"]["data-harness-panel"],h.lower())
            self.assertEqual(t["context"]["data-progress-task"],"Modeling")
            for row in t["rows"]:
                a=row["attrs"];r=a["data-arm"].upper()
                if r not in runs:
                    self.assertEqual(a["data-status"],"pending")
                else:
                    m=runs[r]["metrics"]
                    self.assertEqual(a["data-status"],"complete")
                    self.assertEqual(a["data-job"],runs[r]["job"])
                    self.assertEqual(m["scored_cases"],500)
                    self.assertEqual(int(row["cells"][1].split()[0]),m["followed_cases"])
                    self.assertAlmostEqual(money(row["cells"][3]),m["realized_pnl_usd"],delta=.006)

    def test_terra_paired_repeat_counts(self):
        d=read("experiments/Q4-repeatability/terra-pi-codex-modeling-solo-results.json")
        for h,pair in d["two_repeat_pairs"].items():
            a,b=d["runs"][h]["R1"],d["runs"][h]["R2"]
            self.assertEqual(pair["first_metrics"],a["metrics"])
            self.assertEqual(pair["second_metrics"],b["metrics"])
            self.assertEqual(pair["first_ledger_sha256"],a["artifact_hashes"]["private/mcp-evidence/ledger/decisions.jsonl"])
            self.assertEqual(pair["second_ledger_sha256"],b["artifact_hashes"]["private/mcp-evidence/ledger/decisions.jsonl"])
            both,skip,lost,gained=[pair[k] for k in ("both_follow","both_skip","R1_only_follow","R2_only_follow")]
            self.assertEqual(both+skip+lost+gained,pair["cases"])
            self.assertEqual(both+lost,a["metrics"]["followed_cases"])
            self.assertEqual(both+gained,b["metrics"]["followed_cases"])
            self.assertEqual(both+skip,pair["agreement_count"])
            self.assertEqual(lost+gained,pair["disagreement_count"])
            n=pair["cases"]
            self.assertAlmostEqual(pair["agreement_pct"],100*(both+skip)/n)
            self.assertAlmostEqual(pair["follow_rate_change_pp"],100*(gained-lost)/n)
            x=(both+lost)/n;y=(both+gained)/n
            chance=x*y+(1-x)*(1-y)
            self.assertAlmostEqual(pair["cohens_kappa"],((both+skip)/n-chance)/(1-chance))
            if "balanced_conditional_concordance" in pair:
                c=pair["balanced_conditional_concordance"]
                self.assertAlmostEqual(c["R1_as_reference"],(both/(both+lost)+skip/(skip+gained))/2)
                self.assertAlmostEqual(c["R2_as_reference"],(both/(both+gained)+skip/(skip+lost))/2)
                self.assertAlmostEqual(c["symmetric_average"],(c["R1_as_reference"]+c["R2_as_reference"])/2)

    def test_terra_completed_triplet_exact_joint(self):
        doc=read("experiments/Q4-repeatability/terra-pi-codex-modeling-solo-results.json")
        tables=[t for t in self.p.tables if t["attrs"].get("data-original-plot")=="q4"
                and t["attrs"].get("data-terra-solo-harness")]
        self.assertEqual(len(tables),len(doc["triplets"]))
        for t in tables:
            h=t["attrs"]["data-terra-solo-harness"].capitalize()
            tri=doc["triplets"][h];runs=doc["runs"][h];joint=json.loads(t["attrs"]["data-joint"])
            self.assertEqual(joint,tri["joint"])
            self.assertEqual(len(runs),3)
            self.assertEqual(sum(v["count"] for v in joint["groups"].values()),500)
            agree=sum(v["count"] for k,v in joint["groups"].items() if k in ("000","111"))
            self.assertEqual(agree,tri["all_three_agreement_count"])
            self.assertAlmostEqual(agree/5,tri["all_three_agreement_pct"])
            for i,k in enumerate(("R1","R2","R3")):
                self.assertEqual(tri["metrics"][k],runs[k]["metrics"])
                self.assertEqual(sum(v["count"] for code,v in joint["groups"].items() if code[i]=="1"),
                                 runs[k]["metrics"]["followed_cases"])
                self.assertAlmostEqual(sum(v["all_follow_pnl_usd"] for code,v in joint["groups"].items() if code[i]=="1"),
                                       runs[k]["metrics"]["realized_pnl_usd"])
            self.assertEqual(tri["chronological_persistence"]["disagree"],500-agree)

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
