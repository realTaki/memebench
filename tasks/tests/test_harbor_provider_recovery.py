"""Host-only failure review tests; no model request or Docker."""
from datetime import datetime, timezone, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
from tasks._harbor.provider_recovery import load

from tasks._harbor.provider_recovery import review
from tasks._harbor.provider import safe_error_code
from tasks.copy_trading_zeroshot.harbor_batch import reviewed_provider_failure


def put(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj)+"\n")


class ExactAgentArchive(unittest.TestCase):
    def test_only_exact_reviewed_archive_changes(self):
        from hashlib import sha256
        from unittest.mock import patch
        from tasks._harbor.provider_recovery import exact_agent_archive_transition
        old={"orchestrate":b"race","Dockerfile":b"old","profile":b"same"}
        new={"orchestrate":b"drain","Dockerfile":b"pinned","profile":b"same"}
        expected={p:(sha256(old[p]).hexdigest(),sha256(new[p]).hexdigest())
                  for p in ("orchestrate","Dockerfile")}
        def git(args, **kwargs):
            revision,path=args[-1].split(":",1)
            return {"old":old,"new":new}[revision][path]
        with patch("tasks._harbor.provider_recovery.subprocess.check_output",side_effect=git):
            self.assertEqual(set(exact_agent_archive_transition(".", "old","new",old,new,expected)),set(expected))
            for path in ("Dockerfile","orchestrate","profile"):
                with self.subTest(path=path):
                    saved=new[path];new[path]=b"unreviewed"
                    with self.assertRaisesRegex(ValueError,"blob transition"):
                        exact_agent_archive_transition(".","old","new",old,new,expected)
                    new[path]=saved
            with self.assertRaisesRegex(ValueError,"input set"):
                exact_agent_archive_transition(".","old","new",old,list(new)+["added"],expected)
            with self.assertRaisesRegex(ValueError,"input set"):
                exact_agent_archive_transition(".","old","new",old,["orchestrate","Dockerfile"],expected)


class ProviderRecovery(unittest.TestCase):
    def fixture(self,root,*,next_trial=True,failed_code="server_error"):
        j=root/"new"; d=j/"case-004__fixture"; e=d/"artifacts/evidence"
        (j/"private").mkdir(parents=True)
        start=datetime(2026,1,1,tzinfo=timezone.utc)
        r={"id":"original","agent_execution":{"started_at":start.isoformat(),
           "finished_at":(start+timedelta(seconds=20)).isoformat()},"exception_info":{"exception_type":"RuntimeError"},
           "verifier_result":None}
        decision={"item":4,"status":"unanswered","follow":None,"submitted_at":None}
        put(d/"result.json",r);put(e/"result.json",decision)
        resources={name:{"cpus":cpu,"memory_bytes":gib*1024**3,"memory_and_swap_bytes":gib*1024**3,
                   "kernel_cgroup":{"cpus":cpu,"memory_bytes":gib*1024**3,"swap_bytes":0}}
                   for name,cpu,gib in (("main",1,6),("mcp-server",2,8))}
        put(d/"resources.json",resources)
        (d/"agent").mkdir();(d/"agent/exit-code.txt").write_text("1\n")
        (d/"agent/diagnostic.txt").write_text('Adapter infrastructure: {"reason": "provider_error"}')
        (e/"query-events.jsonl").write_text('{"event":"dispatch","request":"q"}\n{"event":"completed","request":"q"}\n')
        (e/"query-audit.jsonl").write_text("{}\n")
        events=[{"event":"http","request":"a","status":200,"quota":{"p":"10"}},
                {"event":"response.completed","request":"a","model":"gpt-6-luna","status":"completed",
                 "usage":{"input_tokens":100,"output_tokens":10,"cached_input_tokens":30}},
                {"event":"http","request":"b","status":200,"quota":{"p":"10"}},
                {"event":"response.failed","request":"b","model":"gpt-6-luna","status":"failed","usage":{},
                 "error_code":failed_code}]
        (e/"provider.jsonl").write_text("".join(json.dumps(x)+"\n" for x in events))
        put(j/"stopped.json",{"trial":d.name,"error":"RuntimeError","provider_status":[],"model_mismatch":False})
        put(j/"batch-plan.json",{"evaluation_protocol":"local-query-artifact-native-v2"})
        if next_trial:put(j/"case-005__cancelled/result.json",{"exception_info":{"exception_type":"CancelledError"},"agent_execution":None})
        return j,d,r,decision

    def test_exact_failure_once_and_verified_reader(self):
        with TemporaryDirectory() as td:
            j,d,r,decision=self.fixture(Path(td));out=review(j)
            self.assertEqual(out["item"],4)
            doc=json.loads((j/"private/provider-infrastructure-review.json").read_text())
            self.assertEqual(doc["reported_usage"]["input_tokens_reported"],100)
            self.assertEqual(doc["reported_usage"]["cache_missing_responses"],1)
            self.assertEqual(reviewed_provider_failure(j,d,r,decision)["actual_provider_requests"],2)
            with self.assertRaises(ValueError):review(j)

    def test_native_websocket_error_one_bounded_recovery(self):
        for code in ("other","rate_limit_exceeded","authentication_error"):
            with self.subTest(code=code),TemporaryDirectory() as td:
                j,d,r,decision=self.fixture(Path(td));e=d/"artifacts/evidence"
                put(j/"batch-plan.json",{"evaluation_protocol":"local-query-artifact-native-direct-pnl-v5",
                                         "harness":"pi-agent-session","requested_model":"gpt-6-luna"})
                meter=e/"provider.jsonl"
                records=[json.loads(x) for x in meter.read_text().splitlines()]
                rows=[records[1],{"event":"provider_error","request":"b","error_code":code}]
                meter.write_text("".join(json.dumps(x)+"\n" for x in rows))
                (d/"agent/diagnostic.txt").write_text('Adapter infrastructure: '+json.dumps(
                    {"reason":"provider_error","diagnostics":[{"failures":[{"layer":"provider_completion",
                     "stop_reason":"error","provider":{"terminal_event":"error","error_code":code},
                     "http_status":None,"signal_aborted":False}]}]}))
                if code!="other":
                    with self.assertRaises(ValueError):review(j)
                else:
                    review(j)
                    result=reviewed_provider_failure(j,d,r,decision)
                    self.assertEqual(result["reason"],"upstream_native_ws_error_without_terminal")
                    self.assertEqual(result["actual_provider_requests"],2)
                    self.assertEqual(result["failed_terminal_usage"],"not_reported")
                    with self.assertRaises(ValueError):review(j)

    def test_final_ordinal_without_successor(self):
        with TemporaryDirectory() as td:
            j,d,r,decision=self.fixture(Path(td),next_trial=False);review(j)
            self.assertEqual(reviewed_provider_failure(j,d,r,decision)["item"],4)

    def test_never_repeat_same_ordinal_in_prior_chain(self):
        with TemporaryDirectory() as td:
            root=Path(td);j,d,r,decision=self.fixture(root)
            prior=root/"old";old=prior/d.name/"artifacts/evidence/provider.jsonl"
            put(old,{"event":"http","request":"old"})
            put(j/"private/resume.json",{"prior_jobs":[str(prior)]})
            with self.assertRaisesRegex(ValueError,"earlier attempt"):review(j)

    def test_reject_auth_rate_context_and_sealed_answer(self):
        for code in ("rate_limit_exceeded","authentication_error","context_length_exceeded"):
            with self.subTest(code=code),TemporaryDirectory() as td:
                j,d,r,decision=self.fixture(Path(td),failed_code=code)
                with self.assertRaisesRegex(ValueError,"nontransient"):review(j)
        with TemporaryDirectory() as td:
            j,d,r,decision=self.fixture(Path(td))
            put(d/"artifacts/evidence/result.json",{**decision,"status":"submitted","follow":True})
            with self.assertRaisesRegex(ValueError,"sealed"):review(j)

    def test_reject_timeout_http_rejection_and_later_answer(self):
        for kind in ("timeout","rejected","later"):
            with self.subTest(kind=kind),TemporaryDirectory() as td:
                j,d,r,decision=self.fixture(Path(td))
                if kind=="timeout":
                    put(j/"stopped.json",{"trial":d.name,"error":"AgentTimeoutError","provider_status":[],"model_mismatch":False})
                elif kind=="rejected":
                    put(j/"stopped.json",{"trial":d.name,"error":"RuntimeError","provider_status":[429],"model_mismatch":False})
                else:put(j/"case-005__cancelled/result.json",{"agent_execution":{"started_at":"actual"}})
                with self.assertRaises(ValueError):review(j)

    def test_reject_quota_exhaustion_or_missing_terminal(self):
        for kind in ("quota","missing"):
            with self.subTest(kind=kind),TemporaryDirectory() as td:
                j,d,r,decision=self.fixture(Path(td))
                meter=d/"artifacts/evidence/provider.jsonl"
                events=[json.loads(x) for x in meter.read_text().splitlines()]
                if kind=="quota":events[0]["quota"]["p"]="100"
                else:events.pop(1)
                meter.write_text("".join(json.dumps(x)+"\n" for x in events))
                with self.assertRaises(ValueError):review(j)

    def test_later_error_code_and_privacy(self):
        self.assertEqual(safe_error_code({"response":{"error":{"code":"rate_limit_exceeded","message":"secret"}}}),"rate_limit_exceeded")
        self.assertEqual(safe_error_code({"error":{"code":"secret arbitrary value"}}),"other")
        with TemporaryDirectory() as td:
            j,d,r,decision=self.fixture(Path(td))
            with (d/"artifacts/evidence/provider.jsonl").open("a") as f:
                f.write('{"event":"provider_error","request":"b","error_code":"insufficient_quota"}\n')
            with self.assertRaisesRegex(ValueError,"nontransient"):review(j)

class ReviewedToolTransportTests(unittest.TestCase):
    """Exact observed native transport class; no provider/model or live MCP."""
    def fixture(self, root):
        root=Path(root); (root/"private").mkdir()
        trial=root/"case-004__fixture";ev=trial/"artifacts/evidence";ev.mkdir(parents=True)
        ag=trial/"agent";ag.mkdir()
        tele=root/"private/agent-telemetry/case-004";tele.mkdir(parents=True)
        nxt=root/"case-005__cancelled";nxt.mkdir()
        nxt_tele=root/"private/agent-telemetry/case-005";nxt_tele.mkdir()
        mcp=root/"private/mcp-evidence";mcp.mkdir()
        plan={"requested_model":"gpt-6.2-sol","harness":"simple-agent","reasoning_effort":"medium",
              "evaluation_protocol":"local-query-artifact-native-direct-pnl-v5",
              "task_instruction_version":"v5","task_instruction_sha256":"instruction","roster_sha256":"roster"}
        result={"id":"fixture-id","agent_execution":{"started_at":"2026-01-01T00:00:00Z","finished_at":"2026-01-01T00:00:07Z"},
                "exception_info":{"exception_type":"RuntimeError"},"verifier_result":None}
        record={"item":4,"status":"unanswered","follow":None,"submitted_at":None,"roster_sha256":"roster"}
        events=[{"event":"http","status":200,"request":"request"},
                {"event":"response.completed","status":"completed","request":"request","model":"gpt-6.2-sol",
                 "usage_reported":True,"usage":{"input_tokens":5048,"output_tokens":78,"cached_input_tokens":3072}}]
        tool=[{"event":"task_instruction","sha256":"instruction","version":"v5","harness":"simple-agent","model":"gpt-6.2-sol","effort":"medium"},
              {"event":"tool_call","id":"call1","agent":"parent","namespace":"memebench"},
              {"event":"tool_call","id":"call2","agent":"parent","namespace":"memebench"},{"event":"harness_end","status":"failed"}]
        detail={"reason":"unclassified_infrastructure","diagnostics":[{"event":"simple_oauth_error","phase":"agent_consume_output",
                "last_model_role":"parent","tool_failures":[],"leaves":[{"category":"connection_error","exception_kind":"ReadError",
                "phase":"agent_consume_output","phase_source":"last_checkpoint"}]}]}
        def resource(cpus,gib):
            memory=gib*1024**3
            return {"cpus":cpus,"memory_bytes":memory,"memory_and_swap_bytes":memory,
                    "kernel_cgroup":{"cpus":cpus,"memory_bytes":memory,"swap_bytes":0,"host_swap_total_bytes":0}}
        files={root/"batch-plan.json":plan,trial/"result.json":result,ev/"result.json":record,
               trial/"resources.json":{"main":resource(1,6),"mcp-server":resource(2,8)},
               ag/"task-instruction.json":{k:plan[k] for k in ("task_instruction_version","task_instruction_sha256")},
               root/"stopped.json":{"trial":trial.name,"error":"RuntimeError","provider_status":[],"model_mismatch":False},
               mcp/"active.json":{"item":4,"trial":trial.name},mcp/"activate.json":{"item":4,"trial":trial.name},
               nxt/"result.json":{"id":"cancelled","agent_execution":None,"exception_info":{"exception_type":"CancelledError"}}}
        for path,data in files.items():path.write_text(json.dumps(data)+"\n")
        for path in (ev/"provider.jsonl",tele/"provider.jsonl"):
            path.write_text("".join(json.dumps(x)+"\n" for x in events))
        (tele/"session.jsonl").write_text("".join(json.dumps(x)+"\n" for x in tool))
        (ag/"diagnostic.txt").write_text("traceback\nRuntimeError: Adapter infrastructure: "+json.dumps(detail)+"\n")
        (ag/"exit-code.txt").write_text("1\n")
        for path in (ev/"query-events.jsonl",ev/"query-audit.jsonl",tele/"native-tools.jsonl",
                     nxt_tele/"provider.jsonl",nxt_tele/"native-tools.jsonl",nxt_tele/"session.jsonl"):
            path.write_text("")
        return root,trial,result,record

    def source_addressed_fixture(self, root):
        from hashlib import sha256
        job,trial,result,record=self.fixture(root)
        ev=trial/"artifacts/evidence";tele=job/"private/agent-telemetry/case-004"
        mcp=job/"private/mcp-evidence";plan=load(job/"batch-plan.json")
        roster=job/"private/roster.json";admission=mcp/"roster-admission.json"
        put(roster,{"fixture":True});put(admission,{"seed":42})
        aid="sha256:"+"b"*64
        plan.update(agent_image_ref="memebench-agent:simple-"+"a"*64,agent_source_sha256="a"*64,
                    agent_image_id=aid,commit="source",agent_source_commit="source",roster_origin="mcp-server",
                    roster_sha256=sha256(roster.read_bytes()).hexdigest(),
                    server_roster_admission_sha256=sha256(admission.read_bytes()).hexdigest(),
                    evidence_projection="no-name-symbol",evidence_projection_sha256="p")
        record.update({k:plan[k] for k in ("roster_sha256","server_roster_admission_sha256","evidence_projection","evidence_projection_sha256")})
        put(job/"batch-plan.json",plan);put(ev/"result.json",record);put(mcp/"result.json",record)
        resources=load(trial/"resources.json");resources["main"]["image_id"]=aid;put(trial/"resources.json",resources)
        def at(n):return f"2026-01-01T00:00:{n:02d}.000Z"
        trace=[{"event":"task_instruction","sha256":"instruction","version":"v5","harness":"simple-agent","model":"gpt-6.2-sol","effort":"medium"},
               {"event":"tool_call","id":"previous","agent":"parent","namespace":"memebench","name":"token_metadata","args":"{}"},
               {"event":"tool_result","id":"previous","agent":"parent","namespace":"memebench","name":"token_metadata","result":{"content":[{"text":"fixture"}]}},
               {"event":"tool_call","id":"pending1","agent":"parent","namespace":"memebench","name":"wallet_history","args":"{}"},
               {"event":"tool_call","id":"pending2","agent":"parent","namespace":"memebench","name":"token_replies","args":"{}"},
               {"event":"harness_end","status":"failed"}]
        for i,(x,t) in enumerate(zip(trace,(0,1,3,5,5,6)),1):x.update(seq=i,at=at(t))
        def write_rows(path,rs):path.write_text("".join(json.dumps(x)+"\n" for x in rs))
        write_rows(tele/"session.jsonl",trace)
        write_rows(ev/"query-events.jsonl",[
            {"request":"q","event":"dispatch","role":"coin","tool":"token_metadata","arguments":{},"at":at(1)},
            {"request":"q","event":"begin_execute","role":"coin","tool":"token_metadata","at":at(2)},
            {"request":"q","event":"completed","role":"coin","tool":"token_metadata","at":at(3)}])
        provider=[json.loads(x) for x in (ev/"provider.jsonl").read_text().splitlines()]
        provider[0]["observed_at"]=at(0);provider[1]["observed_at"]=at(1)
        provider.extend([{**provider[0],"request":"second","observed_at":at(3)},
                         {**provider[1],"request":"second","observed_at":at(4)}])
        for q in (ev/"provider.jsonl",tele/"provider.jsonl"):write_rows(q,provider)
        nxt=job/"case-005__cancelled";put(nxt/"result.json",{"id":"cancelled","agent_execution":None,
            "exception_info":None,"started_at":at(7),"finished_at":at(9),
            "environment_setup":{"started_at":at(7),"finished_at":at(8)}})
        put(nxt/"config.json",{"fixture":True});(nxt/"trial.log").write_text("")
        return job,trial,result,record

    def test_source_addressed_later_fanout_and_empty_successor(self):
        from tasks._harbor.provider_recovery import review_tool_transport
        from tasks.copy_trading_zeroshot.harbor_batch import reviewed_infrastructure
        with TemporaryDirectory() as root:
            job,trial,result,record=self.source_addressed_fixture(root)
            review_tool_transport(job)
            receipt=load(job/"private/reviewed-infrastructure.json")["reviewed"][0]
            self.assertEqual((receipt["completed_readonly_calls"],receipt["undelivered_readonly_calls"],receipt["actual_provider_requests"]),(1,2,2))
            self.assertEqual(reviewed_infrastructure(job,trial,result,record)["item"],4)
            self.assertEqual(receipt["reported_usage"]["input_tokens_reported"],10096)
            with self.assertRaisesRegex(ValueError,"Already reviewed"):review_tool_transport(job)

    def completed_undelivered_dispatch(self, trial):
        q=trial/"artifacts/evidence/query-events.jsonl"
        entries=[json.loads(x) for x in q.read_text().splitlines()]
        entries.extend([
            {"request":"late","event":"dispatch","role":"wallet","tool":"wallet_history",
             "arguments":{},"at":"2026-01-01T00:00:05.100Z"},
            {"request":"late","event":"begin_execute","role":"wallet","tool":"wallet_history",
             "at":"2026-01-01T00:00:05.200Z"},
            {"request":"late","event":"completed","role":"wallet","tool":"wallet_history",
             "phase":"serialize","at":"2026-01-01T00:00:05.300Z"}])
        q.write_text("".join(json.dumps(x)+"\n" for x in entries))
        return q,entries

    def test_source_addressed_completed_undelivered_readonly(self):
        from tasks._harbor.provider_recovery import review_tool_transport
        from tasks.copy_trading_zeroshot.harbor_batch import reviewed_infrastructure
        with TemporaryDirectory() as root:
            job,trial,result,record=self.source_addressed_fixture(root)
            self.completed_undelivered_dispatch(trial)
            review_tool_transport(job)
            receipt=load(job/"private/reviewed-infrastructure.json")["reviewed"][0]
            self.assertEqual((receipt["completed_readonly_calls"],receipt["undelivered_readonly_calls"],
                              receipt["completed_but_undelivered_readonly_calls"]),(1,2,1))
            self.assertEqual(reviewed_infrastructure(job,trial,result,record)["item"],4)
            self.assertEqual(receipt["reported_usage"]["input_tokens_reported"],10096)
            with self.assertRaisesRegex(ValueError,"Already reviewed"):
                review_tool_transport(job)
            with self.assertRaisesRegex(ValueError,"sealed"):
                reviewed_infrastructure(job,trial,result,{**record,"status":"submitted","follow":True})

    def continued_fixture(self, root):
        from hashlib import sha256
        from tasks._harbor.provider_recovery import review_tool_transport
        from tasks.copy_trading_zeroshot.harbor_batch import reviewed_infrastructure
        root=Path(root);parent=root/"original";parent.mkdir();job=root/"resumed";job.mkdir()
        old,t0,r0,record0=self.source_addressed_fixture(parent)
        p0=load(old/"batch-plan.json")
        p0.update(size=10,seed=42,configuration="benchmark/config.json",mcp_source_commit="mcp",queue_sha256="queue")
        put(old/"batch-plan.json",p0)
        resources=load(t0/"resources.json")
        resources["mcp-server"].update(image_id="sha256:"+"c"*64,container_id="d"*64)
        put(t0/"resources.json",resources)
        review_tool_transport(old)
        invalid=reviewed_infrastructure(old,t0,r0,record0)
        _,t,r,record=self.source_addressed_fixture(job)
        t.rename(job/"case-008__fixture");t=job/"case-008__fixture"
        (job/"case-005__cancelled").rename(job/"case-009__cancelled")
        telemetry=job/"private/agent-telemetry"
        (telemetry/"case-004").rename(telemetry/"case-008")
        (telemetry/"case-005").rename(telemetry/"case-009")
        p={**p0,"commit":"continuation","transport_recovery_original_job":old.name,
           "transport_recovery_review_sha256":invalid["review_sha256"],
           "transport_recovery_mcp_source":p0["mcp_source_commit"],
           "transport_recovery_mcp_image_id":resources["mcp-server"]["image_id"],
           "transport_recovery_mcp_container_id":resources["mcp-server"]["container_id"]}
        put(job/"batch-plan.json",p);put(t/"resources.json",resources)
        lineage=[{"item":i,"job":old.name,"status":"answered"} for i in range(1,4)]
        put(job/"private/resume.json",{"prior_jobs":[str(old)],"retained":[1,2,3],"missing":list(range(4,11)),
            "execution_lineage":lineage,"invalidated_infrastructure_attempts":[invalid]})
        put(old/"private/tool-transport-recovery-dispatched.json",
            {"job":str(job),"agent_source_commit":p["agent_source_commit"],"agent_image_id":p["agent_image_id"],
             "plan_sha256":sha256((job/"batch-plan.json").read_bytes()).hexdigest(),"review_sha256":invalid["review_sha256"]})
        record.update(item=8,sample_id="fixture",release="release")
        for x in (t/"artifacts/evidence/result.json",job/"private/mcp-evidence/result.json",job/"private/mcp-evidence/decision.json"):
            put(x,record)
        for x in ("active.json","activate.json"):put(job/"private/mcp-evidence"/x,{"item":8,"trial":t.name})
        put(job/"stopped.json",{"trial":t.name,"error":"RuntimeError","provider_status":[],"model_mismatch":False})
        r["agent_execution"]["finished_at"]="2026-01-01T00:00:07Z";put(t/"result.json",r)
        q,events=self.completed_undelivered_dispatch(t)
        events[-1]["at"]="2026-01-01T00:00:06.200Z"
        events.extend([
            {"request":"shutdown","event":"dispatch","role":"coin","tool":"token_replies","arguments":{},"at":"2026-01-01T00:00:06.250Z"},
            {"request":"shutdown","event":"begin_execute","role":"coin","tool":"token_replies","at":"2026-01-01T00:00:06.260Z"},
            {"request":"shutdown","event":"completed","role":"coin","tool":"token_replies","phase":"serialize","at":"2026-01-01T00:00:06.300Z"}])
        q.write_text("".join(json.dumps(x)+"\n" for x in events))
        audit={"tool":"token_replies","arguments":{},"rows":0,"count":0,"bytes":0,"sha256":sha256(b"").hexdigest(),"next_offset":None}
        put(t/"artifacts/evidence/query-audit.jsonl",audit)
        nxt=job/"case-009__cancelled"
        put(nxt/"result.json",{"id":"cancelled","agent_execution":None,"exception_info":{"exception_type":"CancelledError"}})
        for rel in ("artifacts/evidence/provider.jsonl","artifacts/agent/native-tools.jsonl"):
            x=nxt/rel;x.parent.mkdir(parents=True,exist_ok=True);x.write_text("")
        return job,t,r,record,old

    def test_distinct_continuation_shutdown_and_zero_audit(self):
        from tasks._harbor.provider_recovery import review_tool_transport, verified_continued_transport, verify_continued_transport_lineage
        with TemporaryDirectory() as root:
            job,trial,result,record,old=self.continued_fixture(root)
            review_tool_transport(job)
            receipt=load(job/"private/reviewed-infrastructure.json")["reviewed"][0]
            self.assertEqual((receipt["completed_readonly_calls"],receipt["undelivered_readonly_calls"],
                receipt["completed_during_child_shutdown_readonly_calls"],receipt["verified_zero_row_query_audits"]),(1,2,2,1))
            review,predecessor=verified_continued_transport(job)
            self.assertEqual((review["item"],predecessor["item"]),(8,4))
            old_resume=load(job/"private/resume.json")
            new={"prior_jobs":[str(old),str(job)],"retained":list(range(1,8)),"missing":[8,9,10],
                 "invalidated_infrastructure_attempts":[*old_resume["invalidated_infrastructure_attempts"],review],
                 "execution_lineage":[*old_resume["execution_lineage"],*
                                      [{"item":i,"job":job.name,"status":"answered"} for i in range(4,8)]]}
            self.assertEqual(len(verify_continued_transport_lineage(job,new,review,predecessor)),64)
            for wrong in ("retained","missing","execution_lineage","invalidated_infrastructure_attempts","prior_jobs"):
                with self.subTest(wrong=wrong),self.assertRaises(ValueError):
                    verify_continued_transport_lineage(job,{**new,wrong:new[wrong][1:]},review,predecessor)
            put(job/"private/tool-transport-recovery-dispatched.json",{})
            with self.assertRaisesRegex(ValueError,"already dispatched"):verified_continued_transport(job)

    def test_distinct_continuation_rejects_mutation_and_unsafe_shutdown(self):
        from tasks._harbor.provider_recovery import review_tool_transport
        for fault in ("late_after_exit","not_preissued","wrong_args","submit","duplicate","incomplete","nonzero_audit",
                      "unmatched_audit","file","accepted","unknown_successor","successor_tokens","marker","previous_attempt"):
            with self.subTest(fault=fault),TemporaryDirectory() as root:
                job,t,r,record,old=self.continued_fixture(root)
                q=t/"artifacts/evidence/query-events.jsonl"
                es=[json.loads(x) for x in q.read_text().splitlines()]
                a=t/"artifacts/evidence/query-audit.jsonl"
                if fault=="late_after_exit":es[-1]["at"]="2026-01-01T00:00:07.010Z"
                elif fault=="not_preissued":es[-3]["tool"]="token_history";es[-2]["tool"]="token_history";es[-1]["tool"]="token_history"
                elif fault=="wrong_args":es[-3]["arguments"]={"limit":1}
                elif fault=="submit":
                    for e in es[-3:]:e["tool"]="submit_follow"
                elif fault=="duplicate":es.extend([{**e,"request":"duplicate"} for e in es[-3:]])
                elif fault=="incomplete":es.pop()
                elif fault=="nonzero_audit":put(a,{**load(a),"rows":1})
                elif fault=="unmatched_audit":put(a,{**load(a),"arguments":{"limit":1}})
                elif fault=="file":put(job/"private/query-files/case-008/result.json",{})
                elif fault=="accepted":put(job/"private/mcp-evidence/decision.json",{**record,"status":"submitted","follow":True})
                elif fault=="unknown_successor":put(job/"case-009__cancelled/agent/inference.json",{})
                elif fault=="successor_tokens":put(job/"case-009__cancelled/artifacts/evidence/provider.jsonl",{"event":"http"})
                elif fault=="marker":put(old/"private/tool-transport-recovery-dispatched.json",{})
                elif fault=="previous_attempt":put(old/"case-008__prior/artifacts/evidence/provider.jsonl",{"event":"http"})
                q.write_text("".join(json.dumps(x)+"\n" for x in es))
                with self.assertRaises(ValueError):review_tool_transport(job)
                self.assertFalse((job/"private/reviewed-infrastructure.json").exists())

    def test_fresh_transport_mcp_exact_image_owner_and_cgroup(self):
        from tasks._harbor.provider_recovery import verify_retired_transport_mcp,verify_new_transport_mcp
        with TemporaryDirectory() as root:
            job,t,r,record,old=self.continued_fixture(root)
            prior=load(t/"resources.json");old_id=prior["mcp-server"]["container_id"]
            verify_retired_transport_mcp([],old_id,"memebench-new-mcp")
            for c in ({"ID":old_id,"Names":"retired"},{"ID":"x","Names":"memebench-other-mcp"},
                      {"ID":"x","Names":"case-008__x-main-1"}):
                with self.assertRaises(ValueError):verify_retired_transport_mcp([c],old_id,"memebench-new-mcp")
            ins={"Id":"e"*64,"Image":prior["mcp-server"]["image_id"],"State":{"Running":True,"Pid":123},
                 "HostConfig":{"NanoCpus":2_000_000_000,"Memory":8*1024**3,"MemorySwap":8*1024**3},
                 "Config":{"Labels":{"org.memebench.shared-mcp-root":str(job)}}}
            kernel=prior["mcp-server"]["kernel_cgroup"]
            self.assertEqual(verify_new_transport_mcp(ins,prior,job,kernel)["new_mcp"]["container_id"],"e"*64)
            for field,value in (("Id",old_id),("Image","sha256:"+"f"*64),("State",{"Running":False,"Pid":123}),
                                ("Config",{"Labels":{"org.memebench.shared-mcp-root":"/wrong"}})):
                with self.assertRaises(ValueError):verify_new_transport_mcp({**ins,field:value},prior,job,kernel)
            with self.assertRaises(ValueError):verify_new_transport_mcp(ins,prior,job,{**kernel,"cpus":3})

    def replayed_pages_fixture(self, root):
        """A first fault, two actual pending file-backed read-only requests."""
        from tasks.copy_trading_zeroshot.mcp.evidence_projection import projection_sha256
        from tasks.copy_trading_zeroshot.mcp.query_artifacts import materialize
        job,t,r,record=self.source_addressed_fixture(root)
        ev=t/"artifacts/evidence";tele=job/"private/agent-telemetry/case-004"
        plan=load(job/"batch-plan.json");plan.update(size=10,evidence_projection_sha256=projection_sha256())
        put(job/"batch-plan.json",plan)
        record.update(sample_id="fixed-sample",release={"fixture":True},
                      evidence_projection_sha256=plan["evidence_projection_sha256"])
        for f in (ev/"result.json",job/"private/mcp-evidence/result.json",job/"private/mcp-evidence/decision.json"):put(f,record)
        session=list(map(json.loads,(tele/"session.jsonl").read_text().splitlines()))
        session[3]["name"]="token_history"
        (tele/"session.jsonl").write_text("".join(json.dumps(e)+"\n" for e in session))
        q,events=self.completed_undelivered_dispatch(t)
        for e in events[-3:]:e["tool"]="token_history";e["role"]="coin"
        events[-1]["at"]="2026-01-01T00:00:06.200Z"
        events.extend([
            {"request":"reply","event":"dispatch","role":"coin","tool":"token_replies","arguments":{},"at":"2026-01-01T00:00:06.250Z"},
            {"request":"reply","event":"begin_execute","role":"coin","tool":"token_replies","at":"2026-01-01T00:00:06.260Z"},
            {"request":"reply","event":"completed","role":"coin","tool":"token_replies","phase":"serialize","at":"2026-01-01T00:00:06.300Z"}])
        q.write_text("".join(json.dumps(e)+"\n" for e in events))
        pages={"token_history":{"rows":[{"value":"history"}],"count":1,"next_offset":None},
               "token_replies":{"rows":[{"value":"reply"}],"count":1,"next_offset":None}}
        with TemporaryDirectory() as td:
            for name,page in pages.items():materialize(Path(td),ev/"query-audit.jsonl",name,{},page)
        return job,t,r,record,pages

    def mock_page_replay(self, job, pages):
        """Mock input acquisition only; real deterministic materialization,
        audit equality, chronology and receipt gates remain under test."""
        from contextlib import ExitStack
        from unittest.mock import patch,Mock
        tools=Mock()
        tools.tool_schemas=[{"name":name,"input_schema":{"type":"object","properties":{},"additionalProperties":False}} for name in pages]
        tools.side_effect=lambda name,**args:pages[name]
        task=Mock();task.run_with_tool.return_value=tools
        sample={"sample_id":"fixed-sample","first_buy_timestamp":"2024-01-01T00:00:00Z","first_buy_block_id":123}
        roster={"release":{"fixture":True},"dataset":{"fixture":True}}
        stack=ExitStack()
        stack.enter_context(patch("tasks.copy_trading_zeroshot.CopyTrading.from_dataset",return_value=task))
        stack.enter_context(patch("tasks.copy_trading_zeroshot.harbor_batch.load_case",return_value=(sample,roster)))
        stack.enter_context(patch("tasks.copy_trading_zeroshot.release.verify_files",return_value=1))
        stack.enter_context(patch("tasks.copy_trading_zeroshot.evaluation_identity.evaluator_identity",return_value={}))
        stack.enter_context(patch("tasks.copy_trading_zeroshot.agent.contract.bind_role_tools",return_value=tools))
        stack.enter_context(patch("tasks.copy_trading_zeroshot.mcp.evidence_projection.mask_page",side_effect=lambda arm,name,page,**kw:page))
        return stack

    def test_independently_replayed_nonempty_pages_and_initial_lineage(self):
        from tasks._harbor.provider_recovery import (review_tool_transport,verified_replayed_transport,
            verify_replayed_transport_lineage,READONLY_PAGE_REPLAY,READONLY_REPLAY_EXECUTOR)
        with TemporaryDirectory() as root:
            job,t,r,record,pages=self.replayed_pages_fixture(root)
            with self.assertRaises(ValueError):review_tool_transport(job) # no exact replay proof
            with self.mock_page_replay(job,pages):
                review_tool_transport(job,page_replay=(job,job))
                verified,page=verified_replayed_transport(job)
                self.assertEqual((verified["item"],page["queries"]),(4,2))
                self.assertEqual(len(page["executor_sha256"]),64)
                self.assertTrue((job/"private"/READONLY_REPLAY_EXECUTOR).is_file())
                review=load(job/"private/reviewed-infrastructure.json")["reviewed"][0]
                self.assertEqual((review["verified_replayed_query_audits"],review["completed_during_child_shutdown_readonly_calls"]),(2,2))
                chain={"prior_jobs":[str(job)],"retained":[1,2,3],"missing":list(range(4,11)),
                    "invalidated_infrastructure_attempts":[verified],
                    "execution_lineage":[{"item":i,"job":job.name,"status":"answered"} for i in range(1,4)]}
                self.assertEqual(len(verify_replayed_transport_lineage(job,chain,verified)),64)
                for k in ("prior_jobs","retained","missing","invalidated_infrastructure_attempts","execution_lineage"):
                    with self.assertRaises(ValueError):verify_replayed_transport_lineage(job,{**chain,k:chain[k][1:]},verified)
                proof=job/"private"/READONLY_PAGE_REPLAY
                altered={**load(proof),"first_buy_block_id":456};put(proof,altered)
                with self.assertRaisesRegex(ValueError,"page replay|replay receipt differs|page proof"):verified_replayed_transport(job)

    def test_configured_replayer_subprocess_fails_closed(self):
        import os,sys,subprocess
        from unittest.mock import patch
        from tasks._harbor.provider_recovery import _page_replay_result
        parent={"pins":{"mcp":"1.30.0","pyarrow":"26.0.1"},"packages":{"mcp":"2.4.1","pyarrow":"27.0.0"},
                "requirements_mcp_sha256":"r","mcp_dockerfile_sha256":"d"}
        child={**parent,"packages":{"mcp":"1.30.0","pyarrow":"26.0.1"}}
        with patch("tasks._harbor.provider_recovery._replay_runtime",return_value=parent),patch.dict(
                os.environ,{"MEME_READONLY_REPLAY_PYTHON":sys.executable}),patch(
                "tasks._harbor.provider_recovery.subprocess.check_output") as run:
            run.return_value=json.dumps({"proof":{"fixture":True},"runtime":child})
            self.assertEqual(_page_replay_result(".",".",".")["proof"],{"fixture":True})
            self.assertEqual(run.call_args.args[0][0],sys.executable)
            for wrong in ({**child,"packages":parent["packages"]},{**child,"requirements_mcp_sha256":"wrong"}):
                run.return_value=json.dumps({"proof":{"fixture":True},"runtime":wrong})
                with self.assertRaises(ValueError):_page_replay_result(".",".",".")
            run.side_effect=subprocess.CalledProcessError(1,["replay"])
            with self.assertRaises(subprocess.CalledProcessError):_page_replay_result(".",".",".")

    def test_replayed_pages_fail_closed_on_nonexact_audit_or_trace(self):
        from tasks._harbor.provider_recovery import review_tool_transport
        for fault in ("sha","bytes","count","rows","args","wrong_tool","wrong_role","late_after_exit","duplicate",
                      "partial","delivered","submit","local","decision","wrong_release","changed_source","unmatched"):
            with self.subTest(fault=fault),TemporaryDirectory() as root:
                job,t,r,record,pages=self.replayed_pages_fixture(root)
                q=t/"artifacts/evidence/query-events.jsonl";ev=list(map(json.loads,q.read_text().splitlines()))
                au=t/"artifacts/evidence/query-audit.jsonl";audit=list(map(json.loads,au.read_text().splitlines()))
                tele=job/"private/agent-telemetry/case-004/session.jsonl";es=list(map(json.loads,tele.read_text().splitlines()))
                if fault in ("sha","bytes","count","rows"):
                    audit[0][fault if fault!="sha" else "sha256"]="f"*64 if fault=="sha" else 2
                elif fault=="args":audit[0]["arguments"]={"limit":9}
                elif fault=="wrong_tool":audit[0]["tool"]="wallet_history"
                elif fault=="wrong_role":
                    for e in ev[-3:]:e["role"]="wallet"
                elif fault=="late_after_exit":ev[-1]["at"]="2026-01-01T00:00:07.010Z"
                elif fault=="duplicate":ev.extend([{**e,"request":"duplicate"} for e in ev[-3:]])
                elif fault=="partial":ev.pop()
                elif fault=="delivered":
                    es.insert(-1,{"seq":6,"at":"2026-01-01T00:00:05.900Z","event":"tool_result","id":"pending2",
                                  "agent":"parent","name":"token_replies","result":{"content":[{"text":"delivered"}]}})
                    es[-1]["seq"]=7
                elif fault=="submit":es[3]["name"]="submit_follow"
                elif fault=="local":put(job/"private/agent-telemetry/case-004/session-files/file.json",{})
                elif fault=="decision":put(job/"private/mcp-evidence/decision.json",{**record,"status":"submitted","follow":True})
                elif fault=="wrong_release":record["release"]={"fixture":False};put(t/"artifacts/evidence/result.json",record)
                elif fault=="changed_source":
                    p=job/"batch-plan.json";x=load(p);x["agent_source_commit"]="different";put(p,x)
                elif fault=="unmatched":audit.append({**audit[0],"arguments":{"limit":9}})
                for p,rr in ((q,ev),(au,audit),(tele,es)):p.write_text("".join(json.dumps(e)+"\n" for e in rr))
                with self.mock_page_replay(job,pages),self.assertRaises(ValueError):
                    review_tool_transport(job,page_replay=(job,job))
                self.assertFalse((job/"private/reviewed-infrastructure.json").exists())

    def test_completed_undelivered_dispatch_fails_closed(self):
        from tasks._harbor.provider_recovery import review_tool_transport
        for fault in ("submit","unknown","wrong_args","duplicate","after_failure","before_call",
                      "incomplete","failed","wrong_phase","artifact","accepted","ambiguous"):
            with self.subTest(fault=fault), TemporaryDirectory() as root:
                job,trial,result,record=self.source_addressed_fixture(root)
                q,entries=self.completed_undelivered_dispatch(trial)
                trace_path=job/"private/agent-telemetry/case-004/session.jsonl"
                trace=[json.loads(x) for x in trace_path.read_text().splitlines()]
                if fault in ("submit","unknown"):
                    name="submit_follow" if fault=="submit" else "unknown"
                    trace[3]["name"]=name
                    for e in entries[-3:]:e["tool"]=name
                elif fault=="wrong_args":entries[-3]["arguments"]={"limit":5}
                elif fault=="duplicate":entries.extend([{**e,"request":"duplicate"} for e in entries[-3:]])
                elif fault=="after_failure":entries[-1]["at"]="2026-01-01T00:00:06.001Z"
                elif fault=="before_call":entries[-3]["at"]="2026-01-01T00:00:04.999Z"
                elif fault=="incomplete":entries.pop()
                elif fault=="failed":entries[-1]["event"]="failed"
                elif fault=="wrong_phase":entries[-1]["phase"]="submit"
                elif fault=="artifact":(trial/"artifacts/evidence/query-audit.jsonl").write_text("{}\n")
                elif fault=="accepted":
                    record.update(status="submitted",follow=True)
                    put(trial/"artifacts/evidence/result.json",record)
                elif fault=="ambiguous":trace[4]["name"]="wallet_history"
                q.write_text("".join(json.dumps(x)+"\n" for x in entries))
                trace_path.write_text("".join(json.dumps(x)+"\n" for x in trace))
                with self.assertRaises(ValueError):review_tool_transport(job)
                self.assertFalse((job/"private/reviewed-infrastructure.json").exists())

    def test_source_addressed_fanout_negative(self):
        from tasks._harbor.provider_recovery import review_tool_transport
        changes=("submit","unknown","partial_dispatch","failed_dispatch","wrong_args","missing_result","earlier_write",
                 "late_result","bad_trace","result_error","successor_artifact","successor_agent","wrong_image",
                 "tampered_admission","tampered_roster","sealed")
        for change in changes:
            with self.subTest(change=change),TemporaryDirectory() as root:
                job,trial,result,record=self.source_addressed_fixture(root)
                q=trial/"artifacts/evidence/query-events.jsonl";session=job/"private/agent-telemetry/case-004/session.jsonl"
                events=[json.loads(x) for x in q.read_text().splitlines()]
                trace=[json.loads(x) for x in session.read_text().splitlines()]
                if change=="submit":trace[3]["name"]="submit_follow"
                elif change=="unknown":trace[4]["name"]="unknown"
                elif change=="partial_dispatch":events.append({**events[0],"request":"other","tool":"wallet_history","at":trace[3]["at"]})
                elif change=="failed_dispatch":events[-1]["event"]="failed"
                elif change=="wrong_args":events[0]["arguments"]={"limit":3}
                elif change=="missing_result":trace[2]["id"]="different"
                elif change=="earlier_write":trace[1]["name"]=trace[2]["name"]="submit_follow"
                elif change=="late_result":trace[2]["at"]=trace[3]["at"]
                elif change=="bad_trace":trace[4]["seq"]=3
                elif change=="result_error":trace[2]["result"]["isError"]=True
                elif change=="successor_artifact":put(job/"case-005__cancelled/agent/inference.json",{})
                elif change=="successor_agent":
                    p=job/"case-005__cancelled/result.json";r=load(p);r["agent_setup"]={"started_at":"x"};put(p,r)
                elif change=="wrong_image":
                    p=trial/"resources.json";r=load(p);r["main"]["image_id"]="sha256:"+"c"*64;put(p,r)
                elif change=="tampered_admission":put(job/"private/mcp-evidence/roster-admission.json",{"different":True})
                elif change=="tampered_roster":put(job/"private/roster.json",{"different":True})
                elif change=="sealed":
                    record.update(status="submitted",follow=True);put(trial/"artifacts/evidence/result.json",record)
                for p,rows in ((q,events),(session,trace)):p.write_text("".join(json.dumps(x)+"\n" for x in rows))
                with self.assertRaises(ValueError):review_tool_transport(job)

    def test_resume_projection_uses_sealed_arm_only(self):
        from tasks._harbor.provider_recovery import selected_resume_projection
        allowed={"full","no-name-symbol","no-comments"};prior={"evidence_projection":"no-name-symbol"}
        self.assertEqual(selected_resume_projection(None,None,allowed),"full")
        self.assertEqual(selected_resume_projection("no-comments",None,allowed),"no-comments")
        self.assertEqual(selected_resume_projection(None,prior,allowed),"no-name-symbol")
        self.assertEqual(selected_resume_projection("no-name-symbol",prior,allowed),"no-name-symbol")
        for explicit in ("full","no-comments"):
            with self.assertRaisesRegex(ValueError,"different evidence projection"):
                selected_resume_projection(explicit,prior,allowed)
        with self.assertRaisesRegex(ValueError,"unsupported"):
            selected_resume_projection(None,{},allowed)

    def test_same_source_repair_exact_host_and_raw_evaluator_only(self):
        from unittest.mock import patch
        from tasks._harbor.provider_recovery import reviewed_same_source_transport,_TOOL_TRANSPORT_HOST_PATHS
        changes=set(_TOOL_TRANSPORT_HOST_PATHS);raw={"original":b"grader","current":b"grader","mcp":b"grader"}
        canonical_host=b"host"; ancestry=True; canonical_runner=b"runner"
        def fake_git(args,**kwargs):
            if args[1]=="diff":return "\n".join(changes).encode()
            if args[1]=="merge-base":
                if ancestry:return b""
                import subprocess
                raise subprocess.CalledProcessError(1,args)
            rev,path=args[-1].split(":",1)
            if path=="tasks/_harbor/run.py":return canonical_runner if rev=="canonical" else b"runner"
            return raw[rev] if path=="grader" else canonical_host if rev=="canonical" else b"host"
        with patch("tasks._harbor.provider_recovery.subprocess.check_output",side_effect=fake_git),patch(
             "tasks.copy_trading_zeroshot.evaluation_identity.evaluator_identity",return_value={"grader":"normalized"}):
            self.assertTrue(reviewed_same_source_transport(".","original","current","mcp","canonical"))
            changes.add("tasks/_harbor/run_shared.sh")
            self.assertTrue(reviewed_same_source_transport(".","original","current","mcp","canonical",continued=True))
            self.assertFalse(reviewed_same_source_transport(".","original","current","mcp","canonical"))
            changes.add("participant")
            self.assertFalse(reviewed_same_source_transport(".","original","current","mcp","canonical",continued=True))
            changes.remove("participant")
            changes.remove("tasks/_harbor/run_shared.sh")
            changes.remove("tasks/_harbor/run.py")
            self.assertTrue(reviewed_same_source_transport(".","original","current","mcp","canonical"))
            canonical_runner=b"unexpected runner"
            self.assertFalse(reviewed_same_source_transport(".","original","current","mcp","canonical"))
            canonical_runner=b"runner"
            changes.remove("tasks/tests/test_harbor_provider_recovery.py")
            self.assertFalse(reviewed_same_source_transport(".","original","current","mcp","canonical"))
            changes.update(("tasks/tests/test_harbor_provider_recovery.py","tasks/_harbor/run.py"))
            changes.add("participant")
            self.assertFalse(reviewed_same_source_transport(".","original","current","mcp","canonical"))
            changes.remove("participant")
            raw["mcp"]=b"different grader despite normalized map"
            self.assertFalse(reviewed_same_source_transport(".","original","current","mcp","canonical"))
            raw["mcp"]=b"grader";canonical_host=b"different"
            self.assertFalse(reviewed_same_source_transport(".","original","current","mcp","canonical"))
            canonical_host=b"host";ancestry=False
            self.assertFalse(reviewed_same_source_transport(".","original","current","mcp","canonical"))

    def test_explicit_read_error_review_preserves_actual_usage(self):
        from tasks._harbor.provider_recovery import review_tool_transport, REVIEWED_TOOL_TRANSPORT_REASON
        from tasks.copy_trading_zeroshot.harbor_batch import reviewed_infrastructure
        from tasks._harbor.meter import summarize
        with TemporaryDirectory() as temp:
            job,trial,result,record=self.fixture(temp)
            self.assertIsNone(reviewed_infrastructure(job,trial,result,record))
            review=review_tool_transport(job)
            invalid=reviewed_infrastructure(job,trial,result,record)
            self.assertEqual((review["item"],invalid["item"],invalid["reason"],invalid["actual_provider_requests"]),(4,4,REVIEWED_TOOL_TRANSPORT_REASON,1))
            self.assertEqual(invalid["previous_agent_seconds"],7)
            diagnostic=summarize([Path(invalid["meter_path"])])
            self.assertEqual((diagnostic["http_requests"],diagnostic["terminal_responses"],diagnostic["input_tokens_reported"],
                              diagnostic["output_tokens_reported"],diagnostic["cached_input_tokens"]),(1,1,5048,78,3072))
            with self.assertRaisesRegex(ValueError,"Already reviewed"):
                review_tool_transport(job)
            with self.assertRaisesRegex(ValueError,"sealed"):
                reviewed_infrastructure(job,trial,result,{**record,"status":"submitted","follow":True})
            # Even semantically identical whitespace changes break the review's exact hash.
            q=job/"private/agent-telemetry/case-004/session.jsonl"
            q.write_text("".join(line+" \n" for line in q.read_text().splitlines()))
            with self.assertRaisesRegex(ValueError,"source evidence changed"):
                reviewed_infrastructure(job,trial,result,record)

    def test_reject_dispatch_terminal_rejection_and_successor_inference(self):
        from tasks._harbor.provider_recovery import review_tool_transport
        for change in ("dispatch","provider_rejection","successor","wrong_model","wrong_instruction","wrong_diagnostic","tool_result","previous_attempt"):
            with self.subTest(change=change), TemporaryDirectory() as temp:
                job,trial,result,record=self.fixture(temp)
                if change=="dispatch":
                    (trial/"artifacts/evidence/query-events.jsonl").write_text('{"event":"dispatch"}\n')
                if change=="provider_rejection":
                    for p in (trial/"artifacts/evidence/provider.jsonl",job/"private/agent-telemetry/case-004/provider.jsonl"):
                        p.write_text(p.read_text().replace('"status": 200','"status": 429'))
                if change=="successor":
                    p=job/"case-005__cancelled/result.json";r=json.loads(p.read_text());r["agent_execution"]={"started_at":"actual"};p.write_text(json.dumps(r))
                if change=="wrong_model":
                    p=job/"batch-plan.json";r=json.loads(p.read_text());r["requested_model"]="different";p.write_text(json.dumps(r))
                if change=="wrong_instruction":
                    p=trial/"agent/task-instruction.json";r=json.loads(p.read_text());r["task_instruction_sha256"]="different";p.write_text(json.dumps(r))
                if change=="wrong_diagnostic":
                    p=trial/"agent/diagnostic.txt";p.write_text(p.read_text().replace("ReadError","ReadTimeout"))
                if change=="tool_result":
                    p=job/"private/agent-telemetry/case-004/session.jsonl"
                    p.write_text(p.read_text().replace('"event": "harness_end"', '"event": "tool_result"'))
                if change=="previous_attempt":
                    parent=job/"earlier";meter=parent/"case-004__earlier/artifacts/evidence/provider.jsonl"
                    meter.parent.mkdir(parents=True);meter.write_text('{"event":"http","request":"old"}\n')
                    (job/"private/resume.json").write_text(json.dumps({"prior_jobs":[str(parent)]}))
                with self.assertRaises(ValueError):review_tool_transport(job)
                self.assertFalse((job/"private/reviewed-infrastructure.json").exists())

    def test_exact_host_receipt_transition_and_changed_core_rejection(self):
        import subprocess
        from unittest.mock import patch
        from tasks._harbor.provider_recovery import reviewed_transport_source_transition, _REVIEWED_TRANSPORT_SOURCE
        from tasks.copy_trading_zeroshot.evaluation_identity import evaluator_identity, BATCH
        root=Path(__file__).resolve().parents[2]
        old="d1e9152fb60a044290f06516937643af13c9cab5"
        archives={p:subprocess.check_output(["git","show",f"{old}:{p}"],cwd=root) for p in _REVIEWED_TRANSPORT_SOURCE}
        # This migration recognizes two historical blobs only. Later actual
        # evaluator changes must not inherit the migration's equivalence.
        reviewed="b1bb218a5dd1282be6d038b34f1b285af56c926a"
        current={p:subprocess.check_output(["git","show",f"{reviewed}:{p}"],cwd=root) for p in _REVIEWED_TRANSPORT_SOURCE}
        def git_show(args,**kwargs):
            revision,name=args[-1].split(":",1)
            return (archives if revision=="old" else current)[name]
        with patch("tasks._harbor.provider_recovery.subprocess.check_output",side_effect=git_show):
            self.assertTrue(reviewed_transport_source_transition(root,"old","new"))
            for changed in tuple(current):
                original=current[changed];current[changed]=original+b"\n# unrelated actual source change"
                self.assertFalse(reviewed_transport_source_transition(root,"old","new"))
                current[changed]=original
        self.assertEqual(evaluator_identity(root=root,commit=old)[BATCH],evaluator_identity(root=root,commit=reviewed)[BATCH])
        self.assertNotEqual(evaluator_identity(root=root,commit=reviewed)[BATCH],evaluator_identity(root=root)[BATCH])
        current.update({p:(root/p).read_bytes() for p in _REVIEWED_TRANSPORT_SOURCE})
        with patch("tasks._harbor.provider_recovery.subprocess.check_output",side_effect=git_show):
            self.assertFalse(reviewed_transport_source_transition(root,"old","new"))


class ReviewedCodexParentCompletionTests(unittest.TestCase):
    """Visible native event-order review; no inference, Docker or new scoring."""
    def fixture(self,root):
        from hashlib import sha256
        j,d,result,record=ReviewedToolTransportTests().fixture(root)
        e=d/"artifacts/evidence"; t=j/"private/agent-telemetry/case-004"; mp=j/"private/mcp-evidence"
        def events(path,values):
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text("".join(json.dumps(x)+"\n" for x in values))
        plan=load(j/"batch-plan.json")|{"harness":"codex-sdk","requested_model":"gpt-6-luna",
                "size":6,"commit":"a"*40,"mcp_source_commit":"b"*40,"configuration":"profile/config.json"}
        roster={"cases":[{"sample_id":f"{i:032x}"} for i in range(1,7)]}
        put(j/"private/roster.json",roster)
        put(mp/"roster-admission.json",{"origin":"mcp-server"})
        plan["roster_sha256"]=sha256((j/"private/roster.json").read_bytes()).hexdigest()
        plan["server_roster_admission_sha256"]=sha256((mp/"roster-admission.json").read_bytes()).hexdigest()
        put(j/"batch-plan.json",plan);put(j/"native-job-input.json",{"agents":[{"model_name":"gpt-6-luna"}]})
        record|={"sample_id":roster["cases"][3]["sample_id"],"roster_sha256":plan["roster_sha256"]}
        put(e/"result.json",record);put(mp/"result.json",record);put(mp/"decision.json",record)
        u={"input_tokens":100,"cached_input_tokens":30,"output_tokens":10}
        def meter(role,event,**kw):
            return {"role":role,"request":role,"requested_model":"gpt-6-luna",
                    "source":"codex-sdk-turn","web_search_mode":"disabled","event":"native.turn."+event,**kw}
        provider=[meter(role,"requested") for role in ("parent","coin","wallet")]+[
                  meter("coin","completed",usage=u,web_search_observed=False),
                  meter("parent","completed",usage=u,web_search_observed=False),
                  meter("wallet","failed",web_search_observed=None)]
        events(e/"provider.jsonl",provider);events(t/"provider.jsonl",provider)
        (d/"artifacts/agent").mkdir(parents=True);(d/"artifacts/agent/native-tools.jsonl").write_bytes((t/"native-tools.jsonl").read_bytes())
        session=[{"event":"task_instruction","sha256":plan["task_instruction_sha256"],
                  "version":plan["task_instruction_version"],"harness":"codex-sdk","model":"gpt-6-luna","effort":"medium"},
                 {"event":"turn","agent":"parent:parent","status":"started"},
                 {"event":"tool_call","agent":"parent:parent","id":"delegate-1","name":"delegate_specialists"},
                 {"event":"turn","agent":"coin:fresh","status":"started"},
                 {"event":"turn","agent":"wallet:fresh","status":"started"},
                 {"event":"turn","agent":"coin:fresh","status":"completed"},
                 {"event":"turn","agent":"parent:parent","status":"completed"},
                 {"event":"harness_end","status":"failed"}]
        events(t/"session.jsonl",session)
        events(e/"query-events.jsonl",[{"event":kind,"request":"q"} for kind in ("dispatch","begin_execute","completed")])
        diagnostic={"reason":"incomplete_parent_dependencies","diagnostics":[{"event":"codex_sdk_fault",
                    "reason":"incomplete_parent_dependencies","requested_turns":3,"metered_turns":2}]}
        (d/"agent/diagnostic.txt").write_text("RuntimeError: Adapter infrastructure: "+json.dumps(diagnostic)+"\n")
        retained={i:{"status":"answered"} for i in range(1,4)}
        line=[{"item":i,"job":j.name} for i in range(1,4)]
        for i in retained:
            events(j/f"case-{i:03d}__old/artifacts/evidence/provider.jsonl",[
                 meter("parent","requested"),meter("parent","completed",usage=u,web_search_observed=False)])
        return j,d,retained,line,session,provider

    def test_exact_parent_completion_review_once_and_immutable_accounting(self):
        from unittest.mock import patch
        from tasks._harbor.provider_recovery import review_codex_parent_completion, verified_codex_parent_completion, CODEX_PARENT_COMPLETION_REVIEW
        with TemporaryDirectory() as temp:
            j,d,retained,line,_,_=self.fixture(Path(temp))
            with patch("tasks.copy_trading_zeroshot.harbor_batch.read_verified_prior",return_value=(retained,line,set(),[])):
                out=review_codex_parent_completion(j)
                self.assertEqual((out["item"],out["retained_cases"],out["unmetered_specialist_requests"]),(4,3,1))
                self.assertEqual(out["unmetered_specialist_roles"],["wallet"])
                self.assertEqual(out["reported_usage"]["input_tokens_reported"],200)
                self.assertEqual(out["reported_usage"]["cached_input_tokens"],60)
                self.assertEqual(out["reported_usage"]["output_tokens_reported"],20)
                self.assertEqual(out["reported_usage"]["cache_missing_responses"],1)
                self.assertEqual(out["failed_terminal_usage"],"not_reported")
                self.assertEqual(verified_codex_parent_completion(j),out)
                with self.assertRaisesRegex(ValueError,"Already reviewed"):
                    review_codex_parent_completion(j)
                # Previously accepted provider meters are part of the exact receipt.
                p=j/"case-001__old/artifacts/evidence/provider.jsonl"
                p.write_text(p.read_text()+" ")
                with self.assertRaises(ValueError):verified_codex_parent_completion(j)
                self.assertTrue((j/"private"/CODEX_PARENT_COMPLETION_REVIEW).is_file())

    def test_reject_genuine_fault_or_completed_dependency_sealed_or_successor(self):
        from unittest.mock import patch
        from tasks._harbor.provider_recovery import review_codex_parent_completion, CODEX_PARENT_COMPLETION_REVIEW
        for change in ("child_failed_first","delegate_returned","wrong_diagnostic","tool_dispatch_failure","sealed","successor","retained_gap"):
            with self.subTest(change=change),TemporaryDirectory() as temp:
                j,d,retained,line,session,provider=self.fixture(Path(temp))
                e=d/"artifacts/evidence";t=j/"private/agent-telemetry/case-004"
                def events(p,values):p.write_text("".join(json.dumps(x)+"\n" for x in values))
                if change=="child_failed_first":
                    provider[-2],provider[-1]=provider[-1],provider[-2]
                    for p in (e/"provider.jsonl",t/"provider.jsonl"):events(p,provider)
                elif change=="delegate_returned":
                    session.insert(-2,{"event":"tool_result","agent":"parent:parent","id":"delegate-1",
                                       "name":"delegate_specialists","status":"completed"})
                    events(t/"session.jsonl",session)
                elif change=="wrong_diagnostic":
                    p=d/"agent/diagnostic.txt";p.write_text(p.read_text().replace("incomplete_parent_dependencies","sdk_turn_failed"))
                elif change=="tool_dispatch_failure":
                    p=e/"query-events.jsonl";p.write_text(p.read_text().replace('"completed"','"failed"'))
                elif change=="sealed":
                    p=e/"result.json";put(p,load(p)|{"status":"submitted","follow":True})
                elif change=="successor":
                    p=j/"private/agent-telemetry/case-005/provider.jsonl";p.write_text("{}\n")
                elif change=="retained_gap":retained.pop(2)
                with patch("tasks.copy_trading_zeroshot.harbor_batch.read_verified_prior",return_value=(retained,line,set(),[])):
                    with self.assertRaises(ValueError):review_codex_parent_completion(j)
                self.assertFalse((j/"private"/CODEX_PARENT_COMPLETION_REVIEW).exists())


if __name__=="__main__":
    unittest.main()
