"""Hypothetical accepted Terra Z fixture only, never an actual result or website artifact."""
import copy
import hashlib
import json
import math
import re
import statistics
import tempfile
import unittest
from pathlib import Path

from derive_repeat_receipt import (CORE,Q4,TERRA_Z,TERRA_Z_ROLE,TERRA_Z_SCOPE,
                                    TRIM, registry, terra_z_group, terra_z_registry)
from repeat_metrics import RATES,RECEIPT,load_groups,refresh,refresh_progress
from register_terra_z_repeat import terminal_status,instant

ROOT=Path(__file__).resolve().parents[1]
digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
def write(p,o):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(o,indent=2,sort_keys=True)+"\n")

class TerraZFixture(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix="memebench-terra-repeat-fixture-")
        self.addCleanup(self.temp.cleanup);self.repo=Path(self.temp.name)
        self.core=read(ROOT/CORE);self.old=[r for r in registry(ROOT) if not terra_z_group(r["group"])]
        # Only original public reports and derived aggregate receipts; no raw
        # user/private data or live job artifacts. No canonical writes.
        for path in {CORE,TRIM,RATES,RECEIPT,Path("site/index.html"),Path("site/progress/index.html"),
                     *(Path(r["report"]) for r in self.old),
                     Path(self.core["groups"]["Pi"]["ZeroShot"]["Terra"]["report"])}:
            f=self.repo/path;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes((ROOT/path).read_bytes())
        self.old_groups=[g for g in load_groups(ROOT) if not terra_z_group(g["attrs"]["repeat-group"])]
        self.existing={r["job"] for r in self.old}
        self.c=self.core["groups"]["Pi"]["ZeroShot"]["Terra"]
        self.cdoc=read(ROOT/self.c["report"])
        self.fixture_manifest={"schema":"memebench-terra-zeroshot-descriptive-registry-v1","runs":[]}
        self.receipt=read(ROOT/RECEIPT)
        self.receipt["runs"]=[r for r in self.receipt["runs"] if not terra_z_group(r["group"])]
        write(self.repo/RECEIPT,self.receipt)

    def fixture(self,ordinal,*,follow=100,missing=False,partial_cache=True,peer=True):
        jid=f"copy_trading_zeroshot-fixture-only-{ordinal}"
        source=copy.deepcopy(self.cdoc["provenance"]);source.update(
            code_commit="a"*40,batch_sha256="b"*64,ledger_sha256=str(ordinal)*64,
            roster_sha256="c"*64,plan_sha256="d"*64)
        metrics={"scored_cases":200,"followed_cases":follow,"gross_buy_usd":200. if follow else 0.,
                 "realized_pnl_usd":20. if follow else 0.,"return_pct":10. if follow else None}
        usage=({"meter_files_present":0,"usage":{}} if missing else
               {"meter_files_present":200,"usage":{"input_tokens_reported":1000,"output_tokens_reported":100,
                    "cached_input_tokens":100,"cache_metered_input_tokens":500 if partial_cache else 1000,
                    "usage_scope":"native-sdk-turn"}})
        doc={"schema":"memebench-terra-zeroshot-descriptive-repeat-v1","status":"native_complete_independently_verified",
             "job":jid,"ordinal":ordinal,"scope":TERRA_Z_SCOPE,"model":"gpt-6.1-terra","harness":"pi-agent-session",
             "reasoning_effort":"medium","seed":42,"count":200,"projection":"full","timeout_seconds":300,
             "dataset":self.core["task_rosters"]["ZeroShot"]["dataset"],"frozen_source":"a"*40,
             "historical_core_job":self.c["job"],"historical_core_report_sha256":self.c["report_sha256"],
             "independent_terminal_receipt_sha256":"e"*64,"qualification_sha256":"f"*64,
             "actual_live_start_receipt_sha256":"1"*64,"provenance":source,
             "ordered_cohort_sha256":self.core["task_rosters"]["ZeroShot"]["ordered_identity_sha256"],
             "provider_block_policy":"explicit-provider-block-v1","native_terminal_status":"COMPLETE exit=0 END0",
             "actual_execution_topology":{"own_mcp":True,"parallel_trials_per_arm":1,"scope":TERRA_Z_SCOPE,
                 "condition":"peer-loaded" if peer else "solo","observed_peer_jobs":["copy_trading_modeling-fixture-peer"] if peer else []},
             "metrics":metrics,"status_counts":{"answered":197,"timeout":1,"no_answer":2},
             "provider_blocked":{"count":1,"ordinals":[66],"score_treatment":"no_answer_zero_trade"},
             "observations":{"selected_all_scored_usage":usage,"selected_time_per_task_seconds":32.5}}
        path=Q4/f"terra-zeroshot-pi-r{ordinal}.json";write(self.repo/path,doc)
        entry={"job":jid,"ordinal":ordinal,"harness":"Pi","report":str(path),
               "report_sha256":digest(self.repo/path),"terminal_receipt_sha256":doc["independent_terminal_receipt_sha256"]}
        self.fixture_manifest["runs"].append(entry);write(self.repo/TERRA_Z,self.fixture_manifest)
        return doc,entry

    def rebind(self,doc,entry):
        write(self.repo/entry["report"],doc);entry["report_sha256"]=digest(self.repo/entry["report"])
        write(self.repo/TERRA_Z,self.fixture_manifest)

    def full_receipt(self):
        # Merely an isolated aggregate fixture for testing the render path.
        # Authoritative production derive() independently checks native files.
        receipt=copy.deepcopy(self.receipt)
        for r in terra_z_registry(self.repo,self.core,self.existing):
            d=r["doc"];p=d["provenance"];m=d["metrics"]
            rr={k:v for k,v in r.items() if k!="doc"}
            rr.update({"ledger_sha256":p["ledger_sha256"],"roster_sha256":p["roster_sha256"],
                       "ordered_cohort_sha256":self.core["task_rosters"]["ZeroShot"]["ordered_identity_sha256"],
                       "observed_timeouts":d["status_counts"]["timeout"],
                       "observed_no_answers":d["status_counts"]["no_answer"],
                       "observed_provider_blocks":d.get("provider_blocked",{}).get("count",0),
                       "full":{"cases":m["scored_cases"],"copied":m["followed_cases"],"invested":m["gross_buy_usd"],
                               "pnl":m["realized_pnl_usd"],"roi":m["return_pct"]}})
            receipt["runs"].append(rr)
        write(self.repo/RECEIPT,receipt)

    def test_no_registry_no_phantom(self):
        self.assertEqual(terra_z_registry(self.repo,self.core,self.existing),[])
        actual=load_groups(self.repo)
        self.assertEqual(len(actual),9)
        for a,b in zip(actual,self.old_groups,strict=True):
            self.assertEqual(a["attrs"]["repeat-group"],b["attrs"]["repeat-group"])
            self.assertEqual(a["runs"],b["runs"])

    def test_fixture_r2_adds_exact_core_once_and_both_surfaces_use_full_means(self):
        doc,_=self.fixture(2,follow=100)
        self.full_receipt()
        groups=load_groups(self.repo)
        self.assertEqual(len(groups),10);self.assertEqual(sum(len(g["runs"]) for g in groups),41)
        for prev,new in zip(self.old_groups,groups[:9],strict=True):
            self.assertEqual(prev["runs"],new["runs"])
        g=groups[-1];self.assertEqual(g["attrs"]["repeat-group"],"terra-pi-zero")
        rows=g["runs"];self.assertEqual([r["role"] for r in rows],["core",TERRA_Z_ROLE])
        self.assertEqual([r["copied"] for r in rows],[117,100])
        self.assertTrue(all("trim-cases" not in r and r["cases"]==200 for r in rows))
        self.assertEqual((rows[1]["timeouts"],rows[1]["provider-blocks"],rows[1]["no-answers"]),(1,1,2))
        self.assertEqual((rows[1]["token-input"],rows[1]["token-cached"],rows[1]["token-cache-metered"]),(1000,100,500))
        self.assertIsNone(rows[1]["cost"]) # incomplete cache input cannot become zero billing
        home,_=refresh((self.repo/"site/index.html").read_text(),self.repo)
        self.assertIn('data-repeat-group="terra-pi-zero"',home)
        self.assertIn('data-token-cache-metered="500"',home)
        self.assertIn('data-provider-blocks="1"',home)
        self.assertIn('data-peer-load="peer-loaded"',home)
        self.assertNotIn('id="trim-extremes"',home)
        progress=refresh_progress((self.repo/"site/progress/index.html").read_text(),groups)
        mean_pnl=statistics.mean([self.c["metrics"]["realized_pnl_usd"],doc["metrics"]["realized_pnl_usd"]])
        self.assertIn(f'data-mean-pnl="{mean_pnl}"',progress)
        self.assertIn('data-mean-copied="108.5"',progress)
        self.assertIn('108.5/200 mean · n=2',progress)
        self.assertIn('1 timeout, 1 provider block, 1 other no answer',progress)
        self.assertEqual(10,progress.count('class="core-repeat-aggregate"'))

    def test_fixture_r3_all_skip_roi_undefined_unknown_meter_and_no_extra_core(self):
        self.fixture(2,follow=100,partial_cache=False)
        self.fixture(3,follow=0,missing=True,peer=False)
        self.full_receipt();groups=load_groups(self.repo);rows=groups[-1]["runs"]
        self.assertEqual([r["repeat"] for r in rows],["Core","R2","R3"])
        self.assertEqual(len({r["job"] for r in rows}),3)
        self.assertEqual(len(groups),10);self.assertEqual(sum(len(g["runs"]) for g in groups),42)
        self.assertIsNone(rows[-1]["roi"]);self.assertEqual(rows[-1]["pnl"],0)
        self.assertIsNone(rows[-1]["token-input"]);self.assertIsNone(rows[-1]["token-cached"]);self.assertIsNone(rows[-1]["cost"])
        self.assertEqual(rows[-1]["peer-load"],"solo")
        # All full P&L observations count; ROI uses the defined investment pairs only.
        self.assertEqual(statistics.mean(r["copied"] for r in rows),217/3)
        self.assertEqual(len([r for r in rows if r["roi"] is not None]),2)
        progress=refresh_progress((self.repo/"site/progress/index.html").read_text(),groups)
        self.assertIn('72.33/200 mean · n=3',progress)

    def test_reject_unverified_source_receipt_or_bad_identity(self):
        d,e=self.fixture(2)
        original=copy.deepcopy(d)
        for mutate in (
            lambda r:r.update(status="queued"),
            lambda r:r.update(ordered_cohort_sha256="0"*64),
            lambda r:r.update(independent_terminal_receipt_sha256="0"*64),
            lambda r:r["provenance"].update(configuration={"path":"other","sha256":"0"*64}),
            lambda r:r["provider_blocked"].update(count=3,ordinals=[1,2,3]),
            lambda r:r["metrics"].update(return_pct=90.),
            lambda r:r["actual_execution_topology"].update(condition="solo"),
        ):
            bad=copy.deepcopy(original);mutate(bad);self.rebind(bad,e)
            with self.assertRaises(AssertionError):terra_z_registry(self.repo,self.core,self.existing)
        self.rebind(original,e)
        e["report_sha256"]="0"*64;write(self.repo/TERRA_Z,self.fixture_manifest)
        with self.assertRaises(AssertionError):terra_z_registry(self.repo,self.core,self.existing)

    def test_reject_duplicate_job_missing_predecessor_excess_gap(self):
        _,e=self.fixture(2)
        with self.assertRaises(AssertionError):terra_z_registry(self.repo,self.core,self.existing|{e["job"]})
        self.fixture_manifest["runs"]=[];self.fixture(3)
        with self.assertRaises(AssertionError):terra_z_registry(self.repo,self.core,self.existing)
        self.fixture_manifest["runs"]=[];d2,e2=self.fixture(2);d3,e3=self.fixture(3)
        d3["job"]=d2["job"];e3["job"]=d2["job"];self.rebind(d3,e3)
        with self.assertRaises(AssertionError):terra_z_registry(self.repo,self.core,self.existing)

    def test_live_native_fixture_cannot_enter_acceptance(self):
        j=self.repo/"processing/harbor-jobs/fixture/zero/copy_trading_zeroshot-fixture"
        j.mkdir(parents=True)
        root=j.parent.parent
        (root/"status.log").write_text("fixture START\nfixture LAUNCH zero\n")
        write(j/"result.json",{"finished_at":None,"stats":{"n_completed_trials":199}})
        with self.assertRaises(AssertionError):terminal_status(j)
        (root/"status.log").write_text("fixture START\nfixture LAUNCH zero\nfixture COMPLETE zero exit=0\nfixture END zero=0 modeling=0\n")
        # Even coordinator END alone is not a valid native terminal if the
        # authoritative result is incomplete.
        with self.assertRaises(AssertionError):terminal_status(j)
        self.assertEqual(instant("2027-01-01T01:00:00"),instant("2027-01-01T01:00:00Z"))

if __name__=="__main__":
    unittest.main()
