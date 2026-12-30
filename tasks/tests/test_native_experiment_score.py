"""Invented receipts and exact economic influence checks, not benchmark inference."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from experiments import native_score as s
from experiments import native_entry as entry


class ReviewedModelingCompletionFixture(unittest.TestCase):
    """Invented post-completion artifacts; no provider or native replay."""
    def fixture(self,job):
        trial="harbor__fixture";d=job/trial;private=job/"private"
        rr=private/"completion-reconciliation";mcp=private/"mcp-evidence"
        commit="0452f99159b41cfa89d35914f90ac24047c880dc"
        script=s.git_blob(commit,"tasks/copy_trading_modeling/harbor/tests/test.sh").replace(b"expected_size=200",b"expected_size=500",1)
        prompt=dict(zip(s.PROMPT_FIELDS,(s.MODELING_PROMPT_VERSION,s.MODELING_PROMPT_SHA)))
        plan={"commit":commit,"artifact_hashes":{"tests/test.sh":sha256(script).hexdigest()},"agent_image_id":"original-image",**prompt}
        evidence={"metrics":{"scored_cases":500,"realized_pnl_usd":5.25},"decisions":500}
        reward=evidence["metrics"]
        def put(f,o):f.parent.mkdir(parents=True,exist_ok=True);f.write_text(json.dumps(o)+"\n")
        def write(f,b):f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(b)
        def resources(cpu,gib,img):
            mem=gib*1024**3
            return {"cpus":cpu,"memory_bytes":mem,"memory_and_swap_bytes":mem,"image_id":img,
                    "kernel_cgroup":{"cpus":cpu,"memory_bytes":mem,"swap_bytes":0}}
        original={"id":"fixture-id","verifier_result":None,"exception_info":{"exception_type":"RuntimeError",
                  "exception_message":"Modeling harness stopped; see private diagnostic and evaluator ledger"}}
        diagnostic={"event":"modeling_harbor_failure","harness":"simple-agent","exit_code":0,"stdout_present":True,
                    "stderr_present":False,"reason":"structured_adapter_error",
                    "diagnostics":[{"event":"modeling_bridge_error","fault":{"stage":"call_tool","exception_kinds":["ReadError"]}}]}
        files={job/"batch-plan.json":plan,job/"result.json":{"stats":{"n_errored_trials":1,"n_completed_trials":1}},
            job/"resources.json":{"resource_limits_verified":True},job/"native-job-input.json":{},
            private/"roster/roster.json":{},mcp/"result.json":evidence,mcp/"progress.json":{"phase":"complete","submitted":500,"issued_ordinal":None},
            mcp/"roster-admission.json":{},mcp/"egress.json":{},mcp/"lane-config.json":{},
            d/"result.json":original,d/"resources.json":{"main":resources(1,6,"original-image"),"mcp-server":resources(2,8,"evaluator-image")},
            d/"agent/diagnostic.txt":diagnostic,d/"agent/task-instruction.json":prompt,d/"artifacts/evidence/result.json":evidence,
            rr/"stdout.json":{"synthetic":False,**reward},rr/"reward.json":reward}
        for f,o in files.items():put(f,o)
        session=[{"event":"task_instruction","harness":"simple-agent","model":s.TERRA,"effort":"medium",
                  "version":s.MODELING_PROMPT_VERSION,"sha256":s.MODELING_PROMPT_SHA},
                 {"event":"mcp_bridge_recovery","status":"reconnecting","tool":"current_signal","submitted":2,
                  "fault":{"bridge_stage":"call_tool","exception_kinds":["ReadError"]}},
                 {"event":"mcp_bridge_recovery","status":"recovered","tool":"current_signal","submitted":2}]
        for i in range(500):
            session.extend(({"event":"tool_result","name":"current_signal"},{"event":"tool_result","name":"submit_follow"}))
        session.extend(({"event":"phase","phase":"complete","submitted":500},{"event":"harness_end","status":"complete"}))
        for i,row in enumerate(session,1):row["seq"]=i
        meter=[{"event":"http","status":200,"request":"a"},{"event":"response.completed","status":"completed","request":"a","model":s.TERRA,
               "usage":{"input_tokens":10,"output_tokens":1,"cached_input_tokens":5},"usage_reported":True}]
        for f in (private/"agent-telemetry/provider.jsonl",d/"artifacts/evidence/provider.jsonl"):
            write(f,"".join(json.dumps(x)+"\n" for x in meter).encode())
        write(private/"session.jsonl","".join(json.dumps(x)+"\n" for x in session).encode())
        for f in (mcp/"accepted-times.jsonl",mcp/"ledger/decisions.jsonl",d/"exception.txt"):write(f,b"fixture\n")
        write(d/"agent/exit-code.txt",b"0\n");write(rr/"test.sh",script)
        review={"schema":"memebench-modeling-postcompletion-review-v1","reason":"completed_evaluator_merged_diagnostic_host_receipt_failure",
            "original_harbor_status":"STOP","native_final_stdout_available":False,"native_verifier_available":False,
            "model_calls":0,"trial":trial,"trial_id":"fixture-id","offline_verifier":{"exited":0,"network":"none",
            "image_id":"evaluator-image","script_sha256":sha256(script).hexdigest()},
            "artifact_hashes":{str(f.relative_to(job)):sha256(f.read_bytes()).hexdigest() for f in job.rglob("*") if f.is_file()}}
        review_path=job/s._MODELING_COMPLETION_REVIEW;put(review_path,review)
        return plan,review,review_path,put,session

    def test_exact_reviewed_completion_and_negative_rehash(self):
        for change in ("valid","tamper","nonzero","raw_claim","different_reward","incomplete_session","unrecovered","unknown_diag",
                       "native_verifier","wrong_script","wrong_model"):
            with self.subTest(change=change),tempfile.TemporaryDirectory() as root:
                job=Path(root);plan,review,path,put,session=self.fixture(job)
                def modify(name,value=None,raw=None,rehash=True):
                    f=job/name
                    if raw is not None:f.write_bytes(raw)
                    else:put(f,value)
                    if rehash:review["artifact_hashes"][name]=sha256(f.read_bytes()).hexdigest()
                trial="harbor__fixture";rd="private/completion-reconciliation"
                if change=="tamper":modify(f"{rd}/reward.json",raw=b"tampered",rehash=False)
                elif change=="nonzero":modify(f"{trial}/agent/exit-code.txt",raw=b"1\n")
                elif change=="raw_claim":review["native_final_stdout_available"]=True
                elif change=="different_reward":modify(f"{rd}/reward.json",{"scored_cases":500,"realized_pnl_usd":99})
                elif change=="incomplete_session":
                    session[-1]["status"]="failed";modify("private/session.jsonl",raw="".join(json.dumps(x)+"\n"for x in session).encode())
                elif change=="unrecovered":
                    session[2]["status"]="failed";modify("private/session.jsonl",raw="".join(json.dumps(x)+"\n"for x in session).encode())
                elif change=="wrong_model":
                    session[0]["model"]=s.LUNA;modify("private/session.jsonl",raw="".join(json.dumps(x)+"\n"for x in session).encode())
                elif change=="unknown_diag":
                    name=f"{trial}/agent/diagnostic.txt";o=json.loads((job/name).read_text());o["diagnostics"][0]["fault"]["exception_kinds"]=["ValueError"];modify(name,o)
                elif change=="native_verifier":put(job/trial/"verifier/reward.json",{})
                elif change=="wrong_script":modify(f"{rd}/test.sh",raw=b"fake verifier")
                put(path,review)
                if change=="valid":
                    result,provenance=s.reviewed_modeling_completion(job,plan,s.SIMPLE,s.TERRA)
                    self.assertEqual(result["receipt"]["metrics"]["realized_pnl_usd"],5.25)
                    self.assertEqual(provenance["original_harbor_status"],"STOP")
                    self.assertFalse(provenance["original_native_verifier_available"])
                else:
                    with self.assertRaises(ValueError):s.reviewed_modeling_completion(job,plan,s.SIMPLE,s.TERRA)


class ScoreFixture(unittest.TestCase):
    def setUp(self):
        self.n=5
        self.cases=[{"item":i+1,"sample_id":f"{i+1:064x}","row_group":0,"offset":i} for i in range(self.n)]
        self.rows=[{"sample_id":bytes.fromhex(c["sample_id"]),"replay_status":"reconciled",
                    "gross_buy_cost_usd":10,"gross_sell_proceeds_usd":10+p,"net_swap_cashflow_usd":p,
                    "first_trade":{"amount_usd":1},"token_address":f"synthetic-mint-{i}"}
                   for i,(c,p) in enumerate(zip(self.cases,[100,-4,-3,5,2],strict=True))]
        self.release={"invented":"fixture"}
        self.dataset={"ref":"fixture","version":1,"task":{"ref":"fixture","version":1}}
        self.commit="a"*40;self.digest="b"*64;self.prompt=(s.PROMPT_VERSION,"c"*64)
        self.prompt_dict=dict(zip(s.PROMPT_FIELDS,self.prompt))
        self.pack=b'{"schema":"fixture"}'
        self.signal_fields=(s.SIGNAL_IDENTITY_POLICY,sha256(self.pack).hexdigest())
        self.signal_doc=dict(zip(s.SIGNAL_FIELDS,self.signal_fields))
        self.modeling_dataset={**self.dataset,"task":{**self.dataset["task"],"version":2}}
        self.modeling_signal_fields=(s.MODELING_SIGNAL_POLICY,s.MODELING_SIGNAL_PROOF_SHA)
        self.modeling_signal_doc=dict(zip(s.SIGNAL_FIELDS,self.modeling_signal_fields))
        self.v2_receipt={"dataset":self.modeling_dataset["task"]["ref"],"version":2,"status":"ready",
                         "files":[{"name":"examples.parquet","sha256_full_download":s.MODELING_SIGNAL_PROOF_SHA,
                                   "schema_equal_to_verified_local_candidate":True}],
                         "build_manifest":{"original_values_verified":True,
                                           "identity_policy":"examples-verified-initial-creation-v2"}}
        self.qsha=sha256("".join(c["sample_id"]+"\n" for c in self.cases).encode()).hexdigest()
        self.full=self.ledger([False,False,False,True,False])
        self.arm=self.ledger([True,True,True,False,False])
    def ledger(self,votes,statuses=None):
        statuses=statuses or ["answered"]*self.n
        return [dict(item=c["item"],sample_id=c["sample_id"],release=self.release,status=st,follow=v,
                     seconds=300 if st=="timeout" else 1.0,auth_mode="subscription_oauth")
                for c,v,st in zip(self.cases,votes,statuses,strict=True)]

    def test_frozen_v5_zeroshot_and_v6_modeling_prompt(self):
        root=Path(__file__).resolve().parents[2]
        self.assertEqual(s.PROMPT_VERSION,"paper-aligned-copy-pnl-v5-zeroshot-initial-metadata")
        self.assertEqual(sha256((root/s.PROMPT_PATH).read_bytes()).hexdigest(),s.PROMPT_SHA)
        template=(root/"tasks/copy_trading_modeling/harbor/instruction.md").read_bytes()
        self.assertEqual(s.MODELING_PROMPT_VERSION,"paper-aligned-copy-pnl-v6-modeling-dynamic-t")
        self.assertEqual(sha256(template).hexdigest(),s.MODELING_TEMPLATE_SHA)
        self.assertEqual(s.N,200)
        self.assertEqual(s.MODELING_N,500)
        self.assertEqual(s.MODELING_N,entry.MODELING_N)
        self.assertEqual(s.MODELING_ORDERED_SHA,"838d3bfd6e380f1379152c2a9aa3c8d6a2a74a581809311f6f5fc67f5a5876a5")
        self.assertEqual(s.MODELING_CUTOFF,"2024-10-17T14:43:57.963000+00:00")
        rendered=template.decode().replace("{{SEED}}","42").replace("{{SIZE}}","500").replace("{{FIT_SECONDS}}","1800").replace("{{LIVE_SECONDS}}","15000")
        self.assertEqual(sha256(rendered.encode()).hexdigest(),s.MODELING_PROMPT_SHA)
        self.assertNotEqual(s.MODELING_PROMPT_SHA,"b0fde66298e4ea870af2029ab6ffeff1161f704f0912cade01b8ab89953bdf03")
        configs=[]
        for folder in ("Q1-mcp-ablation","Q2-harness-comparison","Q3-model-comparison"):
            configs.extend((root/"experiments"/folder).glob("*/config.json"))
        self.assertEqual(len(configs),11)
        for path in configs:
            profile=json.loads(path.read_text())
            self.assertEqual(s.pick(profile,s.PROMPT_FIELDS),(s.PROMPT_VERSION,s.PROMPT_SHA),path)
            self.assertEqual(profile["signal_identity_policy"],s.SIGNAL_IDENTITY_POLICY)
            self.assertEqual(profile["signal_metadata_proof_sha256"],s.SIGNAL_PROOF_SHA)
            self.assertEqual(profile["evidence_projection_sha256"],s.PROJECTION_SHA)
        self.assertEqual(sha256((root/s.SIGNAL_PROOF_PATH).read_bytes()).hexdigest(),s.SIGNAL_PROOF_SHA)
        self.assertEqual(sha256((root/s.PROJECTION_PATH).read_bytes()).hexdigest(),s.PROJECTION_SHA)
        self.assertEqual(s.signal_identity_proof(s.MODELING_MIN_SOURCE,(s.SIGNAL_IDENTITY_POLICY,s.SIGNAL_PROOF_SHA)),
                         dict(zip(s.SIGNAL_FIELDS,(s.SIGNAL_IDENTITY_POLICY,s.SIGNAL_PROOF_SHA))))
        with self.assertRaises(ValueError):s.qualified_modeling_source("2aa8d21084a1d8d0d3016f5c4d9f5f3e185d54fc")
        with self.assertRaises(ValueError):s.qualified_modeling_source("facb651d370fa5594aa4d6aa01a8048408cf2613")
        with self.assertRaises(ValueError):s.qualified_modeling_source("01036a36642d590ff367e10468d7e3e0f59a5020")
        s.qualified_modeling_source(s.MODELING_MIN_SOURCE)
        self.assertEqual(s.modeling_signal_identity_proof(s.MODELING_MIN_SOURCE,self.modeling_signal_fields),
                         self.modeling_signal_doc)
        terra=json.loads(s.git_blob(s.MODELING_MIN_SOURCE,"benchmarks/copy_trading_modeling/simple-agent+GPT-6.1-Terra-Medium/config.json"))
        self.assertEqual((terra["model"],terra["harness"],terra["reasoning_effort"],terra["context_window_tokens"]),
                         (s.TERRA,s.SIMPLE,"medium",500000))

    def test_all_gpt_baseline_profile_pairs_and_fixed_contrast_scopes(self):
        root=Path(__file__).resolve().parents[2]
        expected={(h,m) for h in (s.SIMPLE,s.PI,s.CODEX) for m in (s.LUNA,s.TERRA,s.SOL,s.ASTRA)}
        self.assertEqual(set(s.MODELING_ARMS.values()),expected)
        self.assertEqual({(h,m) for h,m,e in s.NATIVE_BASELINE_ARMS.values() if e=="full"},expected)
        self.assertEqual(len(s.MODELING_ARMS),12)
        self.assertEqual(len(s.NATIVE_BASELINE_ARMS),12)
        for task in ("copy_trading_zeroshot","copy_trading_modeling"):
            for h,m in expected:
                path=root/"benchmarks"/task/f"{h}+{s.MODEL_LABEL[m]}-Medium"/"config.json"
                cfg=json.loads(path.read_text())
                self.assertEqual((cfg["harness"],cfg["model"],cfg["reasoning_effort"]),(h,m,"medium"),path)
                if "task" in cfg:self.assertEqual(cfg["task"],task,path)
                if "orchestrator" in cfg:self.assertEqual(cfg["orchestrator"],"harbor",path)
        self.assertEqual(s.QUESTIONS,{"Q1":("full","no-name-symbol","no-comments","no-derived-finance","no-basic-metadata"),
                                      "Q2":("full","pi","codex"),"Q3":("full","sol","astra")})
        self.assertEqual(len(s.ARMS),9)
        self.assertEqual(s.Q1_EXTENSION_ARMS,{
            f"{label}-zeroshot-{projection}":(h,s.LUNA,projection)
            for label,h in (("pi",s.PI),("codex",s.CODEX))
            for projection in s.QUESTIONS["Q1"]})
        self.assertFalse(set(s.Q1_EXTENSION_ARMS)&(set(s.ARMS)|set(s.NATIVE_BASELINE_ARMS)))

        self.assertEqual(s.MODELING_ARMS[s.PI],(s.PI,s.LUNA))
        self.assertEqual(s.MODELING_ARMS[f"{s.PI}+{s.TERRA}"],(s.PI,s.TERRA))
        self.assertNotIn("step-5",s.MODEL_LABEL)
        with self.assertRaisesRegex(ValueError,"Unknown Modeling model/harness"):
            s.load_modeling(s.PI,root,"step-5")

    def test_all_registered_v5_native_entries(self):
        # Exercise each actual thin launcher through its exec boundary without
        # starting Harbor or reading real dataset rows.
        expected=0
        with tempfile.TemporaryDirectory() as tmp:
            for question,arms in entry.QUESTIONS.items():
                for arm in arms:
                    with self.subTest(question=question,arm=arm),patch.object(entry.os,"execv") as launch:
                        entry.main(question,[arm,"--shared",tmp,"--examples",tmp,"--dry-run"])
                        launch.assert_called_once()
                        args=launch.call_args.args[1]
                        self.assertEqual(args[-1],"--dry-run")
                        self.assertIn("--paper-sample",args)
                        self.assertEqual(args[args.index("--seed")+1],"42")
                        self.assertEqual(args[args.index("--size")+1],"200")
                        self.assertEqual(args[args.index("--examples-version")+1],"1")
                        if question=="Q1-mcp-ablation":
                            self.assertEqual(args[args.index("--evidence-projection")+1],arm)
                        expected+=1
        self.assertEqual(expected,11)

    def test_all_registered_modeling_native_entries(self):
        root=Path(__file__).resolve().parents[2]
        self.assertEqual(sha256((root/s.MODELING_PROJECTION_PATH).read_bytes()).hexdigest(),s.MODELING_PROJECTION_SHA)
        count=0
        with tempfile.TemporaryDirectory() as tmp:
            for question,arms in entry.QUESTIONS.items():
                for arm in arms:
                    with self.subTest(question=question,arm=arm),patch.object(entry.os,"execv") as launch:
                        entry.main(question,[arm,"--task","copy_trading_modeling","--shared",tmp,"--examples",tmp,"--dry-run"])
                        cmd=launch.call_args.args[1]
                        self.assertIn("benchmarks/copy_trading_modeling/",cmd[cmd.index("--entry")+1])
                        self.assertEqual(cmd[-1],"--dry-run")
                        self.assertEqual(cmd[cmd.index("--seed")+1],"42")
                        self.assertEqual(cmd[cmd.index("--size")+1],"500")
                        self.assertEqual(cmd[cmd.index("--examples-version")+1],"2")
                        profile=json.loads((root/"experiments"/question/arm/"modeling/config.json").read_text())
                        self.assertEqual((profile["count"],profile["fit_seconds"],profile["shared_live_seconds"]),(500,1800,15000))
                        self.assertEqual((profile["ordered_identity_sha256"],profile["cutoff"]),(s.MODELING_ORDERED_SHA,s.MODELING_CUTOFF))
                        self.assertEqual(profile["task_instruction_sha256"],s.MODELING_PROMPT_SHA)
                        self.assertEqual(profile["dataset"]["task"]["version"],2)
                        self.assertEqual(s.pick(profile,s.SIGNAL_FIELDS),self.modeling_signal_fields)
                        self.assertIn(profile["readiness"],("native-modeling-n500-pending-evidence","native-local-qualified"))
                        if question=="Q1-mcp-ablation":self.assertEqual(cmd[cmd.index("--evidence-projection")+1],arm)
                        count+=1
        self.assertEqual(count,11)

    def test_native_server_qualification_is_explicit_no_model(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(entry.os,"execv") as launch:
            args=["full","--task","copy_trading_modeling","--shared",tmp,"--examples",tmp,
                  "--qualify-server-roster"]
            with self.assertRaises(SystemExit):entry.main("Q1-mcp-ablation",args)
            launch.assert_not_called()
            entry.main("Q1-mcp-ablation",args+["--dry-run"])
            cmd=launch.call_args.args[1]
            self.assertIn("--qualify-server-roster",cmd)
            self.assertIn("--dry-run",cmd)
            self.assertEqual(cmd[cmd.index("--seed")+1],"42")
            self.assertEqual(cmd[cmd.index("--size")+1],"500")

    def test_pending_modeling_evidence_dry_run_only(self):
        relative=Path("Q1-mcp-ablation/no-comments/modeling/config.json")
        cfg=json.loads((entry.HERE/relative).read_text())
        with (tempfile.TemporaryDirectory() as tmp,patch.object(entry.os,"execv") as launch,
              patch.object(entry,"HERE",Path(tmp)),patch.object(entry,"MODELING_RELEASE_QUALIFIED",False)):
            p=Path(tmp)/relative;p.parent.mkdir(parents=True)
            for readiness in ("native-modeling-n500-pending-evidence","native-local-configured","native-local-qualified"):
                p.write_text(json.dumps({**cfg,"readiness":readiness}))
                with self.assertRaises(SystemExit):
                    entry.main("Q1-mcp-ablation",["no-comments","--task","copy_trading_modeling",
                               "--shared",tmp,"--examples",tmp])
                launch.assert_not_called()

    def test_versioned_experiment_data_rejects_cross_release(self):
        relative=Path("Q1-mcp-ablation/full/modeling/config.json")
        config=json.loads((entry.HERE/relative).read_text())
        config["dataset"]["task"]["version"]=1
        with (tempfile.TemporaryDirectory() as tmp,patch.object(entry.os,"execv") as launch,
              patch.object(entry,"HERE",Path(tmp))):
            p=Path(tmp)/relative;p.parent.mkdir(parents=True)
            p.write_text(json.dumps(config))
            with self.assertRaises(SystemExit):
                entry.main("Q1-mcp-ablation",["full","--task","copy_trading_modeling",
                               "--shared",tmp,"--examples",tmp,"--dry-run"])
            launch.assert_not_called()
        with patch.object(s,"dataset_identity",return_value=self.modeling_dataset),patch.object(s,"git_blob",return_value=json.dumps(self.v2_receipt).encode()):
            self.assertEqual(s.modeling_signal_identity_proof(self.commit,self.modeling_signal_fields),self.modeling_signal_doc)
            with self.assertRaisesRegex(ValueError,"official V2"):s.modeling_signal_identity_proof(self.commit,self.signal_fields)
        wrong={**self.v2_receipt,"version":1}
        with patch.object(s,"dataset_identity",return_value=self.modeling_dataset),patch.object(s,"git_blob",return_value=json.dumps(wrong).encode()):
            with self.assertRaisesRegex(ValueError,"release receipt"):s.modeling_signal_identity_proof(self.commit,self.modeling_signal_fields)

    def test_modeling_projection_receipts_and_pairing(self):
        source={"service_source_commit":self.commit}
        doc=dict(zip(s.PROJECTION_FIELDS,("no-name-symbol",s.MODELING_PROJECTION_SHA)))
        with patch.object(s,"git_blob",return_value=None):
            with self.assertRaises(ValueError):s.modeling_projection_proof({}, {}, source, "full")
            with self.assertRaises(ValueError):s.modeling_projection_proof({}, {}, source, "no-name-symbol")
        with patch.object(s,"git_blob",return_value=b"mask"),patch.object(s,"MODELING_PROJECTION_SHA",sha256(b"mask").hexdigest()):
            bound=dict(zip(s.PROJECTION_FIELDS,("no-name-symbol",s.MODELING_PROJECTION_SHA)))
            self.assertEqual(s.modeling_projection_proof(bound,bound,source,"no-name-symbol"),bound)
            full=dict(zip(s.PROJECTION_FIELDS,("full",s.MODELING_PROJECTION_SHA)))
            self.assertEqual(s.modeling_projection_proof(full,full,source,"full"),full)
            with self.assertRaises(ValueError):s.modeling_projection_proof(bound,{},source,"no-name-symbol")
            with self.assertRaises(ValueError):s.modeling_projection_proof(bound,bound,source,"full")
        def arm(name,ledger):
            metrics=s.score_subset(self.cases,[d["follow"] for d in ledger],self.rows,list(range(self.n)))
            return {"cases":deepcopy(self.cases),"ledger":deepcopy(ledger),"metrics":metrics,
                    "time":{"fit_seconds":1,"live_seconds":2},"provenance":{"cutoff":"time-a",
                    "ordered_identity_sha256":self.qsha,"task_instruction_sha256":s.MODELING_PROMPT_SHA,
                    **self.modeling_signal_doc,"dataset":self.modeling_dataset,"roster_origin":"mcp-server",
                    "server_roster_admission_sha256":"a"*64,"evidence_projection":s.ARMS[name][2],
                    "progressive_history":{"history_policy":s.MODELING_HISTORY_POLICY,"history_pagination_policy":s.MODELING_PAGINATION_POLICY}}}
        evidence={n:arm(n,self.full if n=="full" else self.arm) for n in s.QUESTIONS["Q2"]}
        with (patch.object(s,"MODELING_N",self.n),patch.object(s,"MODELING_ORDERED_SHA",self.qsha),
              patch.object(s,"MODELING_RELEASE_QUALIFIED",True),
              patch.object(s,"MODELING_CUTOFF","time-a"),patch.object(s,"dataset_identity",return_value=self.modeling_dataset)):
            report=s.build_modeling_report("Q2",evidence,self.rows)
            self.assertEqual(report["task"],"copy_trading_modeling")
            self.assertEqual(report["all_follow_reference"]["followed_cases"],5)
            self.assertEqual(len(report["contrasts"]),3)
            self.assertNotIn("ledger",report["arms"]["full"])
            self.assertNotIn("cases",report["arms"]["full"])
            evidence["pi"]["provenance"]["task_instruction_sha256"]="historic-200"
            with self.assertRaisesRegex(ValueError,"fixed current N500"):s.build_modeling_report("Q2",evidence,self.rows)
            evidence["pi"]["provenance"]["task_instruction_sha256"]=s.MODELING_PROMPT_SHA
            evidence["pi"]["cases"].reverse()
            with self.assertRaises(ValueError):s.build_modeling_report("Q2",evidence,self.rows)

    def test_modeling_n500_rejects_historical_or_wrong_cohort_before_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            job=Path(tmp)
            base={"schema":"memebench-native-modeling-plan-v1","synthetic":False,
                  "evaluation_protocol":s.MODELING_PROTOCOL,
                  "task_instruction_version":s.MODELING_PROMPT_VERSION,
                  "task_instruction_sha256":s.MODELING_PROMPT_SHA,
                  "seed":42,"size":500,"paper_sample":True,"fit_seconds":1800,
                  "shared_live_seconds":15000,"native_trials":1,
                  "ordered_identity_sha256":s.MODELING_ORDERED_SHA,"cutoff":s.MODELING_CUTOFF}
            def save(plan):
                (job/"batch-plan.json").write_text(json.dumps(plan))
                (job/"batch-result.json").write_text(json.dumps({"plan":plan,"receipt":{"synthetic":False},
                                                                 "resource_limits_verified":True}))
            save({**base,"size":200,"shared_live_seconds":6000,
                  "task_instruction_sha256":"b0fde66298e4ea870af2029ab6ffeff1161f704f0912cade01b8ab89953bdf03"})
            with self.assertRaisesRegex(ValueError,"mismatched native Modeling"):s.load_modeling(s.SIMPLE,job)
            save({**base,"ordered_identity_sha256":"0"*64})
            with self.assertRaisesRegex(ValueError,"fixed current N500"):s.load_modeling(s.SIMPLE,job)
            save({**base,"cutoff":"2024-10-18T14:43:57.963000+00:00"})
            with self.assertRaisesRegex(ValueError,"fixed current N500"):s.load_modeling(s.SIMPLE,job)
            save(base)
            with patch.object(s,"MODELING_RELEASE_QUALIFIED",False):
                with self.assertRaisesRegex(ValueError,"qualified local V2 task dataset"):s.load_modeling(s.SIMPLE,job)

    def test_no_mixed_task_dataset_versions_in_analyzer_cli(self):
        with (patch("sys.argv",["native_score.py","--question","Q2","--shared","/unused",
                                "--examples","/unused","--modeling-job","simple-agent=/unused"]),
              patch.object(s,"verify_files") as verify):
            with self.assertRaises(SystemExit):s.main()
            verify.assert_not_called()

    def test_pnl_influence_never_changes_primary(self):
        a=deepcopy(self.full);b=deepcopy(self.arm)
        # Last ordinal is a true timeout, not an answered skip. It must remain
        # in the official denominator; answered-only is descriptive.
        b[-1]["status"]="timeout";b[-1]["seconds"]=300
        result=s.paired_analysis(self.cases,self.rows,a,b)
        self.assertEqual(result["first"]["scored_cases"],5)
        self.assertEqual(result["second"]["scored_cases"],5)
        self.assertEqual(result["first"]["realized_pnl_usd"],5)
        self.assertEqual(result["second"]["realized_pnl_usd"],93)
        self.assertEqual(result["delta"]["realized_pnl_usd"],88)
        self.assertEqual(result["influence"]["top_absolute_pnl_flips"][0]["ordinal"],1)
        self.assertEqual(result["influence"]["exclude_top1_descriptive"]["delta"]["realized_pnl_usd"],-12)
        self.assertEqual(result["influence"]["exclude_top2_descriptive"]["delta"]["realized_pnl_usd"],-7)
        self.assertEqual(result["status_pairs"],{"answered->answered":4,"answered->timeout":1})
        self.assertEqual(result["influence"]["answered_by_both_descriptive"]["retained_count"],4)
        self.assertEqual(result["uncertainty"]["paired_draws"],10_000)
        self.assertEqual(a,self.full)
        self.assertEqual(self.arm[-1]["status"],"answered")

    def test_modeling_time_includes_fit_and_live(self):
        timing=s.modeling_time({"fit_elapsed_ns":30_000_000_000,"live_elapsed_ns":90_000_000_000,"decisions":5})
        self.assertEqual(timing["fit_seconds"],30)
        self.assertEqual(timing["live_seconds"],90)
        self.assertEqual(timing["time_per_task_seconds"],24)
        with self.assertRaises(ValueError):
            s.modeling_time({"fit_elapsed_ns":0,"live_elapsed_ns":1,"decisions":0})

    def test_modeling_receipt_report_pinned_time(self):
        def save(path,doc):
            path.parent.mkdir(parents=True,exist_ok=True);data=json.dumps(doc).encode()
            path.write_bytes(data);return sha256(data).hexdigest()
        prompt=b"model {{SEED}} with {{SIZE}} cases, {{FIT_SECONDS}} fit + {{LIVE_SECONDS}} live"
        digest=sha256(b"model 42 with 5 cases, 1800 fit + 150 live").hexdigest()
        prompt_doc=dict(zip(s.PROMPT_FIELDS,(s.MODELING_PROMPT_VERSION,digest)))
        projection=b"fixture Modeling projection"
        projection_digest=sha256(projection).hexdigest()
        projection_doc=dict(zip(s.PROJECTION_FIELDS,("full",projection_digest)))
        cfg={"harness":s.SIMPLE,"model":s.LUNA,"reasoning_effort":"medium","provider_hosts":["chatgpt.com"]}
        def blob(commit,path,required=True):
            if path==s.MODELING_PROJECTION_PATH:return projection
            if path==s.MODELING_V2_RECEIPT_PATH:return json.dumps(self.v2_receipt).encode()
            return prompt if path.endswith("instruction.md") else json.dumps(cfg).encode()
        with tempfile.TemporaryDirectory() as tmp:
            job=Path(tmp)
            ids=[i.to_bytes(16,"big") for i in range(1,self.n+1)]
            cohort=sha256(b"".join(ids)).hexdigest()
            cases=[{"ordinal":i+1,"signal_time":f"2024-01-02T00:00:0{i}+00:00","signal_block":100+i,
                    "opaque_id_sha256":sha256(sid).hexdigest()} for i,sid in enumerate(ids)]
            roster={"seed":42,"size":self.n,"paper_sample":True,"dataset":self.modeling_dataset,
                    "canonical_commit":self.commit,"schema":"memebench-copy-trading-modeling-seeded-v1",
                    "fit_seconds":1800,"shared_live_seconds":150,"cutoff":"2024-01-01","ordered_identity_sha256":cohort,"cases":cases}
            rsha=save(job/"private/roster/roster.json",roster)
            admission={"schema":"memebench-server-roster-v1","origin":"mcp-server",
                       "task":"copy_trading_modeling","commit":self.commit,"seed":42,"size":self.n,
                       "paper_sample":True,"dataset":self.modeling_dataset,"roster_sha256":rsha,
                       "ordered_identity_sha256":cohort,"identity_field":"ordered_identity_sha256"}
            admission_path=job/"private/mcp-evidence/roster-admission.json"
            admission_digest=save(admission_path,admission)
            plan={"schema":"memebench-native-modeling-plan-v1","commit":self.commit,"synthetic":False,
                  "evaluation_protocol":s.MODELING_PROTOCOL,"history_policy":s.MODELING_HISTORY_POLICY,"history_pagination_policy":s.MODELING_PAGINATION_POLICY,**self.modeling_signal_doc,**prompt_doc,**projection_doc,"seed":42,"size":5,"paper_sample":True,
                  "fit_seconds":1800,"shared_live_seconds":150,"native_trials":1,"cutoff":"2024-01-01",
                  "roster_sha256":rsha,"ordered_identity_sha256":cohort,"network_policy":s.NETWORK_POLICY,
                  "roster_origin":"mcp-server","server_roster_admission_sha256":admission_digest,"dataset":self.modeling_dataset,
                  "execution_topology":"two-agents-shared-mcp","mcp_source_commit":self.commit,
                  "mcp_image_source_commit":"d"*40,"mcp_service_source_sha256":"e"*64,
                  "configuration":"benchmarks/copy_trading_modeling/simple-agent+GPT-6-Luna-Medium/config.json"}
            receipt={"task":"copy_trading_modeling","synthetic":False,"seed":42,"paper_sample":True,
                     "decisions":5,"cutoff":"2024-01-01","roster_sha256":rsha,"fit_limit_seconds":1800,
                     "server_roster_admission_sha256":admission_digest,
                     "shared_live_limit_seconds":150,"fit_elapsed_ns":30_000_000_000,"live_elapsed_ns":90_000_000_000,
                     "metrics":{"scored_cases":5,"followed_cases":1},"history_policy":s.MODELING_HISTORY_POLICY,"history_pagination_policy":s.MODELING_PAGINATION_POLICY,**self.modeling_signal_doc,**projection_doc,
                     "history_final_cutoff":cases[-1]["signal_time"],"history_final_before_block":cases[-1]["signal_block"]}
            save(job/"batch-plan.json",plan)
            save(job/"private/mcp-evidence/result.json",receipt)
            timing_path=job/"private/mcp-evidence/accepted-times.jsonl"
            timings=[{"ordinal":c["ordinal"],"issued_ns":i*2,"durable_ns":i*2+1,
                      "history_cutoff":c["signal_time"],"history_before_block":c["signal_block"]} for i,c in enumerate(cases)]
            timing_path.write_text("".join(json.dumps(row)+"\n" for row in timings))
            ledger_path=job/"private/mcp-evidence/ledger/decisions.jsonl"
            ledger_path.parent.mkdir()
            ledger_path.write_text("".join(json.dumps({"ordinal":i+1,"sample_id":sid.hex(),"follow":i==0})+"\n"
                                            for i,sid in enumerate(ids)))
            lane=job/"private/mcp-evidence/lane-config.json"
            save(lane,{"MEME_MCP_SERVICE_SOURCE_COMMIT":self.commit,"MEME_MCP_SERVICE_SOURCE_SHA256":"e"*64})
            save(job/"resources.json",{"resource_limits_verified":True,"host":{"shared_mcp":True},
                 "services":{"mcp-server":{"image_id":"sha256:"+"1"*64}}})
            save(job/"private/mcp-evidence/egress.json",{"provider_https_ipv4":{"chatgpt.com":["192.0.2.1"]},
                 "ipv6":False,"mcp":"same_bridge","other_web":"reject","host_services":"reject",
                 "external_dns":"disabled_by_agent_resolver_and_bridge_policy","scope":"fixture"})
            save(job/"native-job-input.json",{"agents":[{"model_name":s.LUNA,"kwargs":{"harness":s.SIMPLE,"seed":42,"size":self.n,**prompt_doc}}],
                    "n_attempts":1,"n_concurrent_trials":1})
            trial=job/"modeling__fixture"
            save(trial/"result.json",{"id":"trial","verifier_result":{"rewards":{"scored_cases":5}},
                 "agent_execution":{"started_at":"2024-01-01T00:00:00Z","finished_at":"2024-01-01T00:02:01Z"}})
            save(trial/"agent/task-instruction.json",prompt_doc)
            save(trial/"agent/inference.json",{**prompt_doc,"submitted":5})
            meter=trial/"artifacts/evidence/provider.jsonl"
            meter.parent.mkdir(parents=True)
            meter.write_text(json.dumps({"event":"response.completed","request":"s","model":s.LUNA,
                 "usage":{"input_tokens":50,"cached_input_tokens":20,"output_tokens":10}})+"\n")
            save(job/"batch-result.json",{"plan":plan,"receipt":receipt,"resource_limits_verified":True,
                 "trial_id":"trial","provider_usage":{"models":[s.LUNA],"terminal_responses":1},
                 "provider_identity":{"requested_model":s.LUNA,"returned_model":s.LUNA,"transport":"native-direct"}})
            with (patch.object(s,"MODELING_N",self.n),patch.object(s,"MODELING_PROMPT_SHA",digest),
                  patch.object(s,"MODELING_ORDERED_SHA",cohort),patch.object(s,"MODELING_CUTOFF",roster["cutoff"]),
                  patch.object(s,"MODELING_RELEASE_QUALIFIED",True),
                  patch.object(s,"MODELING_PROJECTION_SHA",projection_digest),
                  patch.object(s,"MODELING_TEMPLATE_SHA",sha256(prompt).hexdigest()),
                  patch.object(s,"dataset_identity",return_value=self.modeling_dataset),patch.object(s,"git_blob",side_effect=blob),
                  patch.object(s,"qualified_modeling_source"),patch.object(s,"evaluator_identity",return_value={"core":"same"}),
                  patch.object(s,"modeling_overlay_source",return_value="e"*64),
                  patch.object(s,"mcp_image_source_fingerprint",return_value="f"*64)):
                report=s.load_modeling(s.SIMPLE,job)
                self.assertEqual(report["time"]["time_per_task_seconds"],24)
                self.assertEqual(report["native_agent_phase_seconds"],121)
                self.assertEqual(report["provider_usage"]["usage"]["input_tokens_reported"],50)
                self.assertEqual(report["provenance"]["ordered_identity_sha256"],cohort)
                self.assertEqual(s.pick(report["provenance"],s.SIGNAL_FIELDS),self.modeling_signal_fields)
                self.assertEqual(report["provenance"]["server_roster_admission_sha256"],admission_digest)
                self.assertEqual(report["provenance"]["roster_origin"],"mcp-server")
                save(admission_path,{**admission,"size":200})
                with self.assertRaisesRegex(ValueError,"server-owned"):s.load_modeling(s.SIMPLE,job)
                save(admission_path,admission)
                wrong_plan={**plan,"roster_origin":"offline-qualification"}
                previous=json.loads((job/"batch-result.json").read_text())
                save(job/"batch-plan.json",wrong_plan)
                save(job/"batch-result.json",{**previous,"plan":wrong_plan})
                with self.assertRaisesRegex(ValueError,"server-owned"):s.load_modeling(s.SIMPLE,job)
                save(job/"batch-plan.json",plan)
                save(job/"batch-result.json",previous)
                self.assertEqual(report["provenance"]["progressive_history"]["verified_signal_boundaries"],5)
                self.assertEqual(report["provenance"]["progressive_history"]["history_pagination_policy"],s.MODELING_PAGINATION_POLICY)
                self.assertEqual(report["provenance"]["mcp_source"]["service_overlay_sha256"],"e"*64)
                self.assertEqual(report["provenance"]["mcp_source"]["declared_image_build_source_sha256"],"f"*64)
                # A stale or incorrectly bounded claim cannot be a dynamic result.
                changed=deepcopy(timings);changed[2]["history_before_block"]-=1
                timing_path.write_text("".join(json.dumps(row)+"\n" for row in changed))
                with self.assertRaisesRegex(ValueError,"boundary"):s.load_modeling(s.SIMPLE,job)
                timing_path.write_text("".join(json.dumps(row)+"\n" for row in timings))
                changed=deepcopy(timings);changed[1]["history_cutoff"]=roster["cutoff"]
                timing_path.write_text("".join(json.dumps(row)+"\n" for row in changed))
                with self.assertRaisesRegex(ValueError,"boundary"):s.load_modeling(s.SIMPLE,job)
                timing_path.write_text("".join(json.dumps(row)+"\n" for row in timings))
                save(lane,{"MEME_MCP_SERVICE_SOURCE_COMMIT":self.commit,"MEME_MCP_SERVICE_SOURCE_SHA256":"0"*64})
                with self.assertRaisesRegex(ValueError,"overlay"):s.load_modeling(s.SIMPLE,job)
                save(lane,{"MEME_MCP_SERVICE_SOURCE_COMMIT":self.commit,"MEME_MCP_SERVICE_SOURCE_SHA256":"e"*64})
                prior=json.loads((job/"batch-result.json").read_text())
                stale=deepcopy(plan);stale["evaluation_protocol"]=s.PROTOCOL;stale["task_instruction_version"]=s.PROMPT_VERSION
                save(job/"batch-plan.json",stale);save(job/"batch-result.json",{**prior,"plan":stale})
                with self.assertRaisesRegex(ValueError,"mismatched native Modeling"):s.load_modeling(s.SIMPLE,job)
                save(job/"batch-plan.json",plan);save(job/"batch-result.json",prior)
                with self.assertRaises(ValueError):s.load_modeling(s.PI,job)
                # Old v5, and a claimed v6 without its actual pagination receipt, are ineligible.
                stale=deepcopy(plan);stale["evaluation_protocol"]="local-query-artifact-native-direct-pnl-v5-modeling-dynamic-t"
                save(job/"batch-plan.json",stale);save(job/"batch-result.json",{**prior,"plan":stale})
                with self.assertRaisesRegex(ValueError,"mismatched native Modeling"):s.load_modeling(s.SIMPLE,job)
                stale=deepcopy(plan);stale.pop("history_pagination_policy")
                save(job/"batch-plan.json",stale);save(job/"batch-result.json",{**prior,"plan":stale})
                with self.assertRaisesRegex(ValueError,"pagination"):s.load_modeling(s.SIMPLE,job)
                bad_receipt={**receipt,"history_pagination_policy":"legacy-offset"}
                save(job/"batch-plan.json",plan);save(job/"batch-result.json",{**prior,"receipt":bad_receipt})
                with self.assertRaisesRegex(ValueError,"pagination"):s.load_modeling(s.SIMPLE,job)
                save(job/"batch-result.json",prior)
                # The identical completed cohort can also be checked for the distinct Terra arm,
                # without introducing mandatory tool use into the evaluator.
                cfg.update(model=s.TERRA,context_window_tokens=500000)
                terra={**plan,"configuration":"benchmarks/copy_trading_modeling/simple-agent+GPT-6.1-Terra-Medium/config.json"}
                save(job/"batch-plan.json",terra)
                ni=json.loads((job/"native-job-input.json").read_text());ni["agents"][0]["model_name"]=s.TERRA
                save(job/"native-job-input.json",ni)
                meter.write_text(meter.read_text().replace(s.LUNA,s.TERRA))
                tr={**prior,"plan":terra,"provider_usage":{"models":[s.TERRA],"terminal_responses":1},
                    "provider_identity":{"requested_model":s.TERRA,"returned_model":s.TERRA,"transport":"native-direct"}}
                save(job/"batch-result.json",tr)
                got=s.load_modeling(s.SIMPLE,job,model=s.TERRA)
                self.assertEqual(got["provenance"]["returned_model"],s.TERRA)
                self.assertEqual(got["provenance"]["runtime_configuration"]["context_window_tokens"],500000)
                self.assertEqual(got["provenance"]["ordered_identity_sha256"],cohort)
                with self.assertRaises(ValueError):s.load_modeling(s.SIMPLE,job)
                with self.assertRaises(ValueError):s.load_modeling(s.PI,job,model=s.TERRA)
                cfg["context_window_tokens"]=272000
                with self.assertRaisesRegex(ValueError,"context"):s.load_modeling(s.SIMPLE,job,model=s.TERRA)

    def test_source_profile_exact_and_required_full(self):
        config=json.dumps({"harness":s.SIMPLE,"model":s.LUNA,"reasoning_effort":"medium"}).encode()
        prompt=b"fixture prompt\n";projection=b"fixture mask module"
        blobs={s.PROMPT_PATH:prompt,s.SIGNAL_PROOF_PATH:self.pack}
        def blob(commit,path,required=True):
            if path.endswith("/config.json"):return config
            return blobs.get(path)
        correct=(s.PROMPT_VERSION,sha256(prompt).hexdigest())
        with (patch.object(s,"git_blob",side_effect=blob), patch.object(s,"PROMPT_SHA",correct[1]),
              patch.object(s,"SIGNAL_PROOF_SHA",self.signal_fields[1]),patch.object(s,"PROJECTION_SHA",sha256(projection).hexdigest())):
            with self.assertRaises(ValueError):
                s.source_profile(self.commit,s.SIMPLE,s.LUNA,"full",correct,None)
            blobs[s.PROJECTION_PATH]=projection
            path,digest=s.source_profile(self.commit,s.SIMPLE,s.LUNA,"full",correct,sha256(projection).hexdigest())
            self.assertEqual(digest,sha256(config).hexdigest())
            self.assertEqual(s.signal_identity_proof(self.commit,self.signal_fields),self.signal_doc)
            with self.assertRaisesRegex(ValueError,"proof"):
                s.signal_identity_proof(self.commit,(s.SIGNAL_IDENTITY_POLICY,"0"*64))
            with self.assertRaises(ValueError):
                s.source_profile(self.commit,s.SIMPLE,s.LUNA,"no-comments",correct,None)
            blobs[s.PROJECTION_PATH]=projection
            self.assertEqual(s.source_profile(self.commit,s.SIMPLE,s.LUNA,"no-comments",correct,
                sha256(projection).hexdigest()),(path,digest))
            with self.assertRaises(ValueError):
                s.source_profile(self.commit,s.SIMPLE,s.LUNA,"no-comments",correct,"bad")

    def write_job(self,job):
        def save(path,obj):
            path.parent.mkdir(parents=True,exist_ok=True)
            raw=json.dumps(obj).encode();path.write_bytes(raw);return sha256(raw).hexdigest()
        projection=dict(zip(s.PROJECTION_FIELDS,("no-comments",self.digest)))
        plan={"evaluation_protocol":s.PROTOCOL,"commit":self.commit,"seed":42,"size":self.n,
              "paper_sample":True,"synthetic":False,"official_cohort":True,"queue_sha256":self.qsha,
              "network_policy":s.NETWORK_POLICY,
              **self.prompt_dict,**projection,**self.signal_doc}
        roster={"schema":"memebench-zeroshot-roster-v1","dataset":self.dataset,"release":self.release,
                "seed":42,"size":self.n,"paper_only":True,"queue_sha256":self.qsha,
                "commit":self.commit,"cases":self.cases}
        roster_sha=save(job/"private/roster.json",roster);plan["roster_sha256"]=roster_sha
        save(job/"batch-plan.json",plan)
        save(job/"private/mcp-evidence/egress.json",{"provider_https_ipv4":{"chatgpt.com":["192.0.2.1"]},
            "ipv6":False,"mcp":"same_bridge","other_web":"reject","host_services":"reject",
            "external_dns":"disabled_by_agent_resolver_and_bridge_policy","scope":"fixture"})
        save(job/"native-job-input.json",{"n_concurrent_trials":1,"n_attempts":1,
            "agents":[{"model_name":s.LUNA,"kwargs":{"harness":s.SIMPLE,**self.prompt_dict}}]})
        # The final case is an actual timeout skip in this invented completed
        # native ledger. Verify timing classification, not just Boolean sums.
        ledger=deepcopy(self.arm);ledger[-1].update(status="timeout",seconds=300)
        ledger_sha=save(job/"private/decisions.json",ledger)
        metrics,_=s.replay_metrics([(c["sample_id"],v["follow"],r) for c,v,r in zip(self.cases,self.arm,self.rows,strict=True)])
        system={"evaluation_protocol":s.PROTOCOL,"model":s.LUNA,"requested_model":s.LUNA,
                "returned_model":s.LUNA,"provider":"openai-codex","reasoning_effort":"medium",
                "auth_mode":"subscription_oauth","harness":s.SIMPLE,"harness_version":"fixture",
                **self.prompt_dict,**projection,**self.signal_doc}
        save(job/"aggregate.json",{"system":system,"task":"copy_trading","dataset":self.dataset,
            "code_commit":self.commit,"configuration":{"path":"fixture/config.json","sha256":"f"*64},
            "queue":{"seed":42,"count":self.n,"paper_only":True},"metrics":metrics,
            "protocol":{"prediction":s.PREDICTION,"scoring":s.SCORING,"web_search":False,"point_in_time_tools":True}})
        details=[]
        for c,v in zip(self.cases,ledger,strict=True):
            item=c["item"]; folder=job/f"case-{item:03d}__fixture"; tid=f"t{item}"
            timed_out=v["status"]=="timeout"
            trial={"id":tid,"agent_execution":{"started_at":"2024-01-01T00:00:00Z",
                    "finished_at":"2024-01-01T00:05:00Z" if timed_out else "2024-01-01T00:00:02Z"}}
            if timed_out:trial["exception_info"]={"exception_type":"AgentTimeoutError"}
            save(folder/"result.json",trial)
            ev={**{k:v[k] for k in ("item","sample_id","release","follow")},
                "status":"unanswered" if timed_out else "submitted",
                "submitted_at":None if timed_out else "2024-01-01T00:00:01Z","roster_sha256":roster_sha,
                "synthetic":False,**projection,**self.signal_doc}
            if timed_out:ev["follow"]=None
            h=save(folder/"artifacts/evidence/result.json",ev)
            save(folder/"agent/task-instruction.json",self.prompt_dict)
            if not timed_out:
                save(folder/"agent/inference.json",{"task_instruction_sha256":self.prompt[1],"native_events":{"compaction_start":0,"compaction_completed":0}})
                meter=folder/"artifacts/evidence/provider.jsonl"
                meter.write_text(json.dumps({"event":"response.completed","request":tid,"model":s.LUNA,"usage":{"input_tokens":3,"output_tokens":1,"cached_input_tokens":2}})+"\n")
            details.append({"item":item,"status":v["status"],"trial_id":tid,"evidence_sha256":h,
                            "execution_commit":self.commit,"job":job.name})
        save(job/"batch-result.json",{"evaluation_protocol":s.PROTOCOL,"synthetic":False,"official_cohort":True,
            "seed":42,"size":self.n,"scored_cases":self.n,"ledger_sha256":ledger_sha,"metrics":metrics,
            "status_counts":{"answered":self.n-1,"timeout":1,"no_answer":0},"cases":details,
            "provider_usage":{"models":[s.LUNA],"terminal_responses":20},**self.prompt_dict,**projection,**self.signal_doc})

    def test_selected_native_receipts_and_tampering(self):
        with tempfile.TemporaryDirectory() as tmp:
            job=Path(tmp)/"job";self.write_job(job)
            with (patch.object(s,"N",self.n),patch.object(s,"QUEUE_SHA",self.qsha),
                  patch.object(s,"PROMPT_SHA",self.prompt[1]),patch.object(s,"SIGNAL_PROOF_SHA",self.signal_fields[1]),
                  patch.object(s,"PROJECTION_SHA",self.digest),
                  patch.object(s,"git_blob",side_effect=lambda commit,path,**k:self.pack if path==s.SIGNAL_PROOF_PATH else json.dumps({"provider_hosts":["chatgpt.com"],"context_window_tokens":272000}).encode()),
                  patch.object(s,"receipt",return_value=self.release),
                  patch.object(s,"dataset_identity",return_value=self.dataset),
                  patch.object(s,"source_profile",return_value=("fixture/config.json","f"*64))):
                result=s.load_arm("no-comments",job)
                self.assertEqual(result["metrics"]["realized_pnl_usd"],93)
                self.assertEqual(result["status_counts"],{"answered":4,"timeout":1,"no_answer":0})
                self.assertEqual(result["ledger"][-1]["status"],"timeout")
                timing=result["observations"]
                self.assertEqual(timing["selected_time_per_task_seconds"],(4*2+300)/5)
                self.assertEqual(timing["answered_only_submission_latency"]["mean_seconds_observed"],1)
                self.assertEqual(timing["answered_only_agent_phase"]["mean_seconds_observed"],2)
                self.assertEqual(timing["selected_all_scored_usage"]["meter_files_missing"],1)
                self.assertEqual(timing["answered_only_usage"]["usage"]["input_tokens_reported"],12)
                self.assertEqual(result["provenance"]["native_network_receipts"][0]["provider_hosts"],["chatgpt.com"])
                self.assertNotIn("192.0.2.1",json.dumps(result["provenance"]))
                self.assertEqual(result["provenance"]["evidence_projection"],"no-comments")
                self.assertEqual(result["provenance"]["evidence_projection_sha256"],self.digest)
                self.assertEqual(s.pick(result["provenance"],s.SIGNAL_FIELDS),self.signal_fields)
                # An aborted consumed attempt is retained in usage, but its
                # missing end time never becomes a zero-second duration.
                interrupted=job/"case-001__failed/artifacts/evidence/provider.jsonl"
                interrupted.parent.mkdir(parents=True)
                interrupted.write_text(json.dumps({"event":"response.failed","request":"failed",
                    "model":s.LUNA,"usage":{"input_tokens":7,"output_tokens":0}})+"\n")
                extra=s.load_arm("no-comments",job)["observations"]
                self.assertEqual(extra["all_consumed_attempt_agent_phase"]["missing"],1)
                self.assertIsNone(extra["all_consumed_agent_seconds_per_scored_task"])
                self.assertEqual(extra["all_consumed_attempt_usage"]["usage"]["input_tokens_reported"],19)
                self.assertEqual(extra["selected_all_scored_usage"]["usage"]["input_tokens_reported"],12)
                with self.assertRaises(ValueError):s.load_arm("no-basic-metadata",job)
                # Change actual native prompt receipt without touching selected summary.
                prompt=job/"case-001__fixture/agent/task-instruction.json"
                orig=prompt.read_text()
                prompt.write_text(json.dumps({**self.prompt_dict,"task_instruction_sha256":"0"*64}))
                with self.assertRaisesRegex(ValueError,"prompt"):s.load_arm("no-comments",job)
                prompt.write_text(orig)
                ev=job/"case-001__fixture/artifacts/evidence/result.json"
                orig=ev.read_text();ev.write_text(orig+" ")
                with self.assertRaisesRegex(ValueError,"evidence"):s.load_arm("no-comments",job)
                ev.write_text(orig)
                summary=job/"batch-result.json"; old_summary=summary.read_text(); evdoc=json.loads(orig)
                evdoc["signal_metadata_proof_sha256"]="1"*64
                tampered=json.dumps(evdoc);ev.write_text(tampered)
                changed=json.loads(old_summary);changed["cases"][0]["evidence_sha256"]=sha256(tampered.encode()).hexdigest()
                summary.write_text(json.dumps(changed))
                with self.assertRaisesRegex(ValueError,"metadata proof"):s.load_arm("no-comments",job)
                ev.write_text(orig);summary.write_text(old_summary)
                ledger=job/"private/decisions.json";ledger.write_text(ledger.read_text()+" ")
                with self.assertRaisesRegex(ValueError,"cohort"):s.load_arm("no-comments",job)

if __name__=="__main__":unittest.main()
