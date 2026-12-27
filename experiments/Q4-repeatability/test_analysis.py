"""Q4-only offline admission regressions; no models, release or Docker calls."""
import importlib.util
import json
import subprocess
import shutil
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("q4_analysis", Path(__file__).with_name("analysis.py"))
q4 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(q4)


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


class FullProjection(unittest.TestCase):
    def setUp(self):
        self.task = "copy_trading_modeling"
        self.digest = sha256(b"modeling projection source").hexdigest()
        self.plan = {"commit": "launch", "mcp_source_commit": "evaluator",
                     "evidence_projection": "full", "evidence_projection_sha256": self.digest}
        self.receipt = {"evidence_projection": "full", "evidence_projection_sha256": self.digest}

    @patch.object(q4, "source_bytes", return_value=b"modeling projection source")
    def test_current_full_passes(self, source):
        self.assertEqual(q4.verify_full_projection(self.task, self.plan, self.receipt), self.receipt)
        self.assertEqual(source.call_count, 2)

    @patch.object(q4, "source_bytes", return_value=b"modeling projection source")
    def test_q1_masked_result_and_mixed_receipts_rejected(self, source):
        for arm in ("no-name-symbol", "no-basic-metadata", "no-comments", "no-derived-finance"):
            with self.subTest(arm=arm):
                for mask_plan, mask_receipt in ((True, True), (False, True), (True, False)):
                    p = self.plan | ({"evidence_projection": arm} if mask_plan else {})
                    r = self.receipt | ({"evidence_projection": arm} if mask_receipt else {})
                    with self.assertRaisesRegex(ValueError, "full, unmasked"):
                        q4.verify_full_projection(self.task, p, r)

    @patch.object(q4, "source_bytes", side_effect=[b"modeling projection source", b"different source"])
    def test_actual_evaluator_projection_source_mismatch(self, source):
        with self.assertRaisesRegex(ValueError, "projection receipt/source differs"):
            q4.verify_full_projection(self.task, self.plan, self.receipt)

    @patch.object(q4.subprocess, "check_output", return_value=b"")
    def test_only_pre_mask_immutable_sources_allow_implicit_full(self, trees):
        p = {"commit": "old", "mcp_source_commit": "old-overlay"}
        self.assertEqual(q4.verify_full_projection(self.task, p, {}),
                         {"evidence_projection": "full", "evidence_projection_sha256": None})
        self.assertEqual(trees.call_count, 2)
        trees.return_value = b"existing projection module"
        with self.assertRaisesRegex(ValueError, "Missing explicit full"):
            q4.verify_full_projection(self.task, p, {})


class ExactCondition(unittest.TestCase):
    def test_prospective_blocks_do_not_enter_old_frozen_condition_or_peer(self):
        with TemporaryDirectory() as tmp:
            job=Path(tmp)
            put(job/"batch-plan.json",{"provider_block_policy":"explicit-provider-block-v1"})
            put(job/"batch-result.json",{})
            with self.assertRaisesRegex(ValueError,"not the predeclared Q4 condition"):
                q4.freeze_identity(job,"copy_trading_zeroshot","unused")
        fields={"configuration":"same","profile_sha256":"same","evaluation_protocol":"same","evidence_projection":"full"}
        old={"mode":"paired",**fields}
        q4.verify_peer_policy([fields],old)
        with self.assertRaises(ValueError):q4.verify_peer_policy([{**fields,"provider_block_policy":"explicit-provider-block-v1"}],old)
        new={**old,"provider_block_policy":"explicit-provider-block-v1"}
        q4.verify_peer_policy([{**fields,"provider_block_policy":"explicit-provider-block-v1"}],new)
        with self.assertRaises(ValueError):q4.verify_peer_policy([fields],new)

    def test_frozen_code_and_images_remain_strict(self):
        identity = {"source_sha256": "source", "mcp_source_sha256": "mcp", "agent_image_id": "image",
                    "evidence_projection": "full", "commit": "commit-a", "roster_sha256": "document-a",
                    "dataset":{"task":{"version":2}},"roster_origin":"mcp-server",
                    "server_roster_admission_sha256":"proof-a"}
        runs = [{"identity": identity | {"commit": f"commit-{i}", "roster_sha256": f"document-{i}",
                                         "server_roster_admission_sha256":f"proof-{i}"},
                 "cases": ["same case"]} for i in range(3)]
        keys = ("source_sha256", "mcp_source_sha256", "agent_image_id", "evidence_projection",
                "dataset","roster_origin")
        q4.verify_frozen_identities(runs, identity, keys)
        for key in keys:
            with self.subTest(key=key):
                altered = runs[:2] + [{"identity": runs[2]["identity"] | {key: "different"}, "cases": ["same case"]}]
                with self.assertRaisesRegex(ValueError, "Repetitions differ"):
                    q4.verify_frozen_identities(altered, identity, keys)
        with self.assertRaisesRegex(ValueError, "prelaunch freeze"):
            q4.verify_frozen_identities(runs, identity | {"source_sha256": "different"}, keys)


class NativeExecution(unittest.TestCase):
    def test_actual_resources_trial_workspace_and_image_receipt(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            job = root / "modeling" / "modeling-candidate"
            job.mkdir(parents=True)
            (root/"status.log").write_text("invented coordinator receipt")
            put(job/"native-job-input.json", {"job_name": job.name, "n_attempts": 1, "n_concurrent_trials": 1,
                                             "retry": {"max_retries": 0}})
            put(job/"result.json", {"id": "job-id", "started_at": "2026-12-25T01:10:00",
                                   "finished_at": "2026-12-25T01:20:00", "n_total_trials": 1})
            trial = {"id": "trial-id", "trial_name": "harbor__test", "config": {"job_id": "job-id"},
                     "started_at": "2026-12-25T01:10:01Z", "finished_at": "2026-12-25T01:19:59Z"}
            put(job/"harbor__test/result.json", trial)
            rel = f"modeling/{job.name}/private"
            lane = {"MEME_TASK":"copy_trading_modeling", "MEME_PERSISTENT":"0", "MEME_INPUT_MODE":"local-release",
                    "MEME_SEED":"42", "MEME_SIZE":"500", "MEME_PAPER_SAMPLE":"1", "MEME_ROSTER_SHA256":"roster",
                    "MEME_MCP_EVIDENCE_DIR": f"/jobs/{rel}/mcp-evidence",
                    "MEME_MCP_QUERY_DIR": f"/jobs/{rel}/query-files", "MEME_MCP_ROSTER_DIR": f"/input/jobs/{rel}/roster"}
            put(job/"private/mcp-evidence/lane-config.json", lane)
            (job/"private/mcp-evidence/server.pid").write_text("5")
            (job/"private/agent-work").mkdir()
            (job/"private/session.jsonl").write_text("{}")
            def service(cpus, gib, char):
                memory = gib*1024**3
                return {"cpus":cpus,"memory_bytes":memory,"memory_and_swap_bytes":memory,
                        "image_id":"sha256:"+char*64,"container_id":char*64,
                        "kernel_cgroup":{"cpus":cpus,"memory_bytes":memory,"swap_bytes":0,"host_swap_total_bytes":0}}
            host = {"architecture":"aarch64","cpu_model":"Neoverse-N1","available_logical_cpus":4,
                    "parallel_trials":1,"swap_total_bytes":0,"shared_mcp":True,
                    "concurrent_agent_ceiling":2,"mcp_cpu_ceiling_shared":True}
            resources={"resource_limits_verified":True,"host":host,
                       "services":{"main":service(1,6,"a"),"mcp-server":service(2,8,"b")}}
            put(job/"resources.json",resources)
            plan={"roster_sha256":"roster","execution_topology":"two-agents-shared-mcp"}
            retention={"exclusive_job_tree":job.name}
            def validate():
                return q4.native_execution(job,"copy_trading_modeling",plan,retention,["trial-id"])
            identity, actual = validate()
            self.assertEqual(identity["agent_image_id"], "sha256:"+"a"*64)
            self.assertEqual(actual["native_job_id"], "job-id")
            self.assertEqual(actual["main_container_ids"], ["a"*64])
            put(job/"harbor__test/result.json", trial | {"config":{"job_id":"reused-job"}})
            with self.assertRaisesRegex(ValueError,"trial stamp"):
                validate()
            put(job/"harbor__test/result.json", trial)
            put(job/"private/mcp-evidence/lane-config.json", lane | {"MEME_MCP_QUERY_DIR":"/other/session"})
            with self.assertRaisesRegex(ValueError,"lane/roster binding"):
                validate()
            put(job/"private/mcp-evidence/lane-config.json", lane | {"MEME_SIZE":"200"})
            with self.assertRaisesRegex(ValueError,"lane/roster binding"):
                validate()
            # New actual server-owned roster is written by the evaluator
            # after lane-config serialization, so its initial digest is empty.
            plan["roster_origin"]="mcp-server"
            server_lane=lane|{"MEME_ROSTER_ORIGIN":"server","MEME_ROSTER_SHA256":"",
                              "MEME_MCP_ROSTER_DIR":f"/jobs/{rel}/roster"}
            put(job/"private/mcp-evidence/lane-config.json",server_lane)
            validate()
            put(job/"private/mcp-evidence/lane-config.json",server_lane|{"MEME_MCP_ROSTER_DIR":f"/input/jobs/{rel}/roster"})
            with self.assertRaisesRegex(ValueError,"lane/roster binding"):
                validate()
            put(job/"private/mcp-evidence/lane-config.json",server_lane)
            resources["services"]["main"]["kernel_cgroup"] = None
            put(job/"resources.json",resources)
            with self.assertRaisesRegex(ValueError,"resources differ"):
                validate()


class ActualPeerCondition(unittest.TestCase):
    @patch.object(q4, "source_bytes", return_value=b"peer profile")
    def test_peer_ids_times_can_differ_but_config_and_actual_overlap_must_match(self, source):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            job = root / "modeling" / "modeling-candidate"
            job.mkdir(parents=True)
            shared = "d"*64
            actual = {"started_at": "2026-12-25T01:10:00+00:00",
                      "finished_at": "2026-12-25T01:20:00+00:00", "mcp_container_id": shared}
            config = "benchmarks/copy_trading_zeroshot/pi-agent-session+GPT-6-Luna-Medium/config.json"
            policy = {"mode": "paired", "configuration": config, "profile_sha256": sha256(b"peer profile").hexdigest(),
                      "evaluation_protocol": "native-v5", "evidence_projection": "full"}
            for name, start, end in (("peer-a", "01:00:00", "01:14:00"), ("peer-b", "01:15:00", "01:30:00"),
                                     ("outside", "01:21:00", "01:32:00")):
                peer = root / "zero" / name
                put(peer/"result.json", {"started_at": f"2026-12-25T{start}Z", "finished_at": f"2026-12-25T{end}Z"})
                put(peer/"batch-plan.json", {"configuration": config, "commit": "peer-source",
                                              "evaluation_protocol": "native-v5", "evidence_projection": "full"})
                put(peer/"resources.json", {"services": {"mcp-server": {"container_id": shared}}})
            actual_peers = q4.actual_peer_overlap(job, actual)
            self.assertEqual([p["job"] for p in actual_peers], ["peer-a", "peer-b"])
            self.assertEqual([(p["overlap_start"], p["overlap_end"]) for p in actual_peers],
                             [("2026-12-25T01:10:00+00:00", "2026-12-25T01:14:00+00:00"),
                              ("2026-12-25T01:15:00+00:00", "2026-12-25T01:20:00+00:00")])
            q4.verify_peer_policy(actual_peers, policy)
            q4.verify_peer_policy(actual_peers[:1], policy)
            q4.verify_peer_policy([], {"mode": "solo"})
            for peers, policy in ((actual_peers, {"mode": "solo"}), ([], policy), (actual_peers, policy | {"configuration": "different"}),
                                  (actual_peers, policy | {"evidence_projection": "no-name-symbol"})):
                with self.assertRaises(ValueError):
                    q4.verify_peer_policy(peers, policy)
            put(root/"zero/peer-a/result.json", {"started_at": "2026-12-25T01:00:00Z", "finished_at": None})
            with self.assertRaisesRegex(ValueError, "Missing actual native"):
                q4.actual_peer_overlap(job, actual)

    def test_stopped_peer_observed_load_never_scored_and_strict(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            job = root / "modeling" / "modeling-complete"
            job.mkdir(parents=True)
            other = root / "zero" / "stopped-peer"
            shared, mcp_image, agent_image = "d"*64, "sha256:"+"e"*64, "sha256:"+"a"*64
            actual = {"started_at": "2026-12-25T01:10:00Z",
                      "finished_at": "2026-12-25T01:20:00Z",
                      "mcp_container_id": shared, "mcp_image_id": mcp_image}
            task = "copy_trading_zeroshot"
            config = q4.DESIGN["conditions"][task]["configurations"][0]
            commit = "c"*40
            profile = {"model": q4.DESIGN["model"], "reasoning_effort": q4.DESIGN["reasoning_effort"],
                       "harness": "simple-agent"}
            profile_raw = json.dumps(profile).encode()
            projection_raw = b"exact full projection"
            projection = sha256(projection_raw).hexdigest()
            prompt = q4.DESIGN["conditions"][task]["task_instruction_sha256"]
            version = q4.design_value(task, "task_instruction_version")
            protocol = q4.design_value(task, "evaluation_protocol")
            plan = {"configuration": config, "commit": commit, "mcp_source_commit": commit,
                    "synthetic": False, "official_cohort": True, "seed": 42, "size": 200,
                    "paper_sample": True, "execution_topology": "two-agents-shared-mcp",
                    "evaluation_protocol": protocol, "requested_model": profile["model"],
                    "reasoning_effort": profile["reasoning_effort"], "harness": profile["harness"],
                    "task_instruction_sha256": prompt, "task_instruction_version": version,
                    "agent_image_id": agent_image, "evidence_projection": "full",
                    "evidence_projection_sha256": projection}
            stamp = {"id": "actual-native-peer", "started_at": "2026-12-25T01:00:00Z",
                     "finished_at": None, "n_total_trials": 200,
                     "stats": {"n_completed_trials": 2, "n_errored_trials": 1, "n_pending_trials": 198,
                               "n_running_trials": 0, "n_cancelled_trials": 0, "n_retries": 0}}
            stopped = {"trial": "case-002__failed", "error": "RuntimeError"}
            def service(image, container, cpu, ram):
                return {"image_id": image, "container_id": container, "cpus": cpu,
                        "memory_bytes": ram, "memory_and_swap_bytes": ram,
                        "kernel_cgroup": {"cpus": cpu, "memory_bytes": ram, "swap_bytes": 0,
                                          "host_swap_total_bytes": 0}}
            resources = {"host": {"shared_mcp": True, "concurrent_agent_ceiling": 2,
                                   "mcp_cpu_ceiling_shared": True, "parallel_trials": 1, "swap_total_bytes": 0},
                         "expected_trials": 200, "trials": {}}
            trials = {}
            for n, name, start, end in ((1,"case-001__good","01:00:00","01:11:00"),
                                        (2,"case-002__failed","01:11:00","01:25:00")):
                resources["trials"][name] = {
                    "main": service(agent_image, str(n)*64, 1, 6*1024**3),
                    "mcp-server": service(mcp_image, shared, 2, 8*1024**3)}
                trials[name] = {"id": f"actual-trial-{n}", "trial_name": name,
                                "started_at": f"2026-12-25T{start}Z", "finished_at": f"2026-12-25T{end}Z",
                                "config": {"job_id": stamp["id"], "agent": {
                                    "model_name": profile["model"], "kwargs": {"harness": profile["harness"],
                                    "task_instruction_sha256": prompt, "task_instruction_version": version}}},
                                "exception_info": None if n == 1 else {"exception_type": "RuntimeError"},
                                "verifier_result": {"rewards": {"scored_cases": 1}} if n == 1 else None}
            failed_ev = {"item": 2, "status": "unanswered", "follow": None, "submitted_at": None,
                         "metrics": None, "evidence_projection": "full", "evidence_projection_sha256": projection}
            ev = other / "case-002__failed/artifacts/evidence/result.json"
            label = Path(config).parent.name
            log = (f"2026-12-25T00:59:59Z LAUNCH zero {label} source={commit}\n"
                   f"2026-12-25T01:26:00Z STOP zero {label} exit=1; preserve native evidence\n")
            def restore():
                put(other/"result.json", stamp); put(other/"batch-plan.json", plan)
                put(other/"stopped.json", stopped); put(other/"resources.json", resources)
                for name, trial in trials.items(): put(other/name/"result.json", trial)
                put(ev, failed_ev); (root/"status.log").write_text(log)
            restore()
            policy = {"mode": "paired", "configuration": config,
                      "profile_sha256": sha256(profile_raw).hexdigest(),
                      "evaluation_protocol": protocol, "evidence_projection": "full"}
            with patch.object(q4, "source_bytes", side_effect=lambda _, path:
                              profile_raw if path == config else projection_raw), patch.object(q4, "verify_prompt"):
                peers = q4.actual_peer_overlap(job, actual)
                q4.verify_peer_policy(peers, policy)
                self.assertEqual(len(peers), 1)
                self.assertEqual(peers[0]["peer_status"], "stopped_observed_load")
                self.assertIsNone(peers[0]["finished_at"])
                self.assertEqual(peers[0]["last_observed_native_trial_finished_at"], "2026-12-25T01:25:00+00:00")
                self.assertEqual(peers[0]["coordinator_stopped_at"], "2026-12-25T01:26:00+00:00")
                self.assertEqual(peers[0]["overlap_end"], "2026-12-25T01:20:00+00:00")
                with self.assertRaises(ValueError): q4.verify_peer_policy(peers, policy | {"profile_sha256":"wrong"})
                with self.assertRaises(ValueError): q4.verify_peer_policy(peers, {"mode":"solo"})
                with self.assertRaises(ValueError):
                    q4.verify_peer_policy(q4.actual_peer_overlap(job, actual | {
                        "started_at":"2026-12-25T01:25:01Z", "finished_at":"2026-12-25T01:30:00Z"}), policy)
                failed = other/"case-002__failed/result.json"
                mutations = [
                    lambda: (other/"stopped.json").unlink(),
                    lambda: put(failed, trials["case-002__failed"] | {"finished_at": None}),
                    lambda: put(failed, trials["case-002__failed"] | {"started_at":"2026-12-25T01:10:00Z"}),
                    lambda: (root/"status.log").write_text(log.replace("01:26:00Z","01:24:00Z")),
                    lambda: put(ev, failed_ev | {"follow": True, "status": "submitted"}),
                    lambda: put(other/"batch-plan.json", plan | {"requested_model":"different"}),
                    lambda: put(other/"batch-plan.json", plan | {"agent_image_id":"sha256:"+"b"*64}),
                    lambda: put(other/"result.json", stamp | {"stats":stamp["stats"] | {"n_retries":1}}),
                    lambda: put(other/"case-001__good/result.json", trials["case-001__good"] | {"verifier_result":None}),
                    lambda: put(other/"stopped.json", stopped | {"trial":"case-001__good"}),
                    lambda: put(other/"batch-plan.json", plan | {"evidence_projection":"no-comments"}),
                ]
                for mutate in mutations:
                    restore()
                    mutate()
                    with self.assertRaises(ValueError):
                        q4.actual_peer_overlap(job, actual)
                restore()
                for changed in ({"mcp_container_id":"f"*64}, {"mcp_image_id":"sha256:"+"f"*64}):
                    with self.assertRaises(ValueError): q4.actual_peer_overlap(job, actual | changed)
                put(other/"batch-result.json", {"not_a_valid_repetition": True})
                with self.assertRaises(ValueError): q4.actual_peer_overlap(job, actual)
                (other/"batch-result.json").unlink()

                # Native Harbor may have started the next trial's container
                # setup before the queue observed the first real failure.
                cancel_name = "case-003__cancelled"
                cancel_dir = other/cancel_name
                cancel_path = cancel_dir/"result.json"
                cancellation = trials["case-002__failed"] | {
                    "id": "actual-trial-3", "trial_name": cancel_name,
                    "started_at": "2026-12-25T01:25:01Z",
                    "finished_at": "2026-12-25T01:25:03Z",
                    "environment_setup": {"started_at": "2026-12-25T01:25:01Z",
                                          "finished_at": "2026-12-25T01:25:02Z"},
                    "exception_info": {"exception_type": "CancelledError"},
                    **{k: None for k in ("agent_setup", "agent_execution", "agent_result",
                                        "verifier", "verifier_result", "step_results")}}
                cancel_stats = stamp["stats"] | {"n_completed_trials": 3,
                                             "n_errored_trials": 2, "n_pending_trials": 197,
                                             "n_cancelled_trials": 1}
                telemetry = other/"private/agent-telemetry/case-003"
                durable = other/"private/mcp-evidence/receipts"/cancel_name
                failed_durable = other/"private/mcp-evidence/receipts/case-002__failed"
                second_cancel = other/"case-004__cancelled"
                historical = (f"2026-12-25T00:30:00Z LAUNCH zero {label} source={commit}\n"
                              f"2026-12-25T00:50:00Z COMPLETE zero {label} exit=0\n")
                later = (f"2026-12-25T01:30:00Z LAUNCH zero {label} source={commit}\n"
                         f"2026-12-25T01:40:00Z COMPLETE zero {label} exit=0\n")
                serial_log = historical + log + later
                def canceled_restore():
                    for d in (cancel_dir, telemetry, durable, failed_durable, second_cancel):
                        if d.exists(): shutil.rmtree(d)
                    restore()
                    put(other/"result.json", stamp | {"stats":cancel_stats})
                    put(cancel_path, cancellation)
                    for p in [telemetry/f for f in ("provider.jsonl","session.jsonl","native-tools.jsonl")] + [
                            cancel_dir/"artifacts/evidence/provider.jsonl",
                            cancel_dir/"artifacts/agent/native-tools.jsonl"]:
                        p.parent.mkdir(parents=True, exist_ok=True)
                        p.write_bytes(b"")
                    (root/"status.log").write_text(serial_log)
                canceled_restore()
                exact = q4.actual_peer_overlap(job, actual)
                q4.verify_peer_policy(exact, policy)
                proof = exact[0]
                self.assertEqual(proof["cancelled_preagent_successor"], cancel_name)
                self.assertEqual(proof["cancelled_preagent_successor_sha256"],
                                 sha256(cancel_path.read_bytes()).hexdigest())
                self.assertEqual(proof["last_observed_native_trial_finished_at"], "2026-12-25T01:25:00+00:00")
                self.assertEqual(proof["cancelled_preagent_successor_finished_at"], "2026-12-25T01:25:03+00:00")
                self.assertIsNone(proof["finished_at"])
                self.assertEqual(proof["overlap_end"], peers[0]["overlap_end"])
                # The unused setup never extends observed load; later
                # unrelated coordinator launches do not alter the window.
                extended = q4.actual_peer_overlap(job, actual | {"finished_at":"2026-12-25T01:28:00Z"})
                self.assertEqual(extended[0]["overlap_end"], "2026-12-25T01:25:00+00:00")
                public = q4.public_peer_overlap(exact)[0]
                self.assertEqual(public["last_observed_native_trial_ordinal"],2)
                self.assertEqual(public["cancelled_preagent_successor_ordinal"],3)
                self.assertNotIn("last_observed_native_trial",public)
                self.assertNotIn("cancelled_preagent_successor",public)
                self.assertNotIn(cancel_name,json.dumps(public))
                self.assertEqual(exact[0]["cancelled_preagent_successor"],cancel_name)
                def bad_log(text):
                    (root/"status.log").write_text(text)
                canceled_mutations = {
                    "second cancellation": lambda: put(second_cancel/"result.json",cancellation),
                    "multiple cancelled counters": lambda: put(other/"result.json",stamp|{"stats":cancel_stats|{"n_cancelled_trials":2}}),
                    "cancelled ordinal mismatch": lambda: put(cancel_path,cancellation|{"trial_name":"case-004__cancelled"}),
                    "cancelled reused native id": lambda: put(cancel_path,cancellation|{"id":"actual-trial-2"}),
                    "cancelled wrong profile": lambda: put(cancel_path,cancellation|{"config":{"job_id":stamp["id"],"agent":{"model_name":"other"}}}),
                    "cancelled nonadjacent name": lambda: cancel_dir.rename(second_cancel),
                    "cancelled agent execution": lambda: put(cancel_path,cancellation|{"agent_execution":{"started_at":"2026-12-25T01:25:02Z"}}),
                    "cancelled verifier": lambda: put(cancel_path,cancellation|{"verifier_result":{"rewards":{"scored_cases":1}}}),
                    "cancelled provider evidence": lambda: (telemetry/"provider.jsonl").write_text("{}\n"),
                    "cancelled session evidence": lambda: (telemetry/"session.jsonl").write_text("{}\n"),
                    "cancelled local tool evidence": lambda: (telemetry/"native-tools.jsonl").write_text("{}\n"),
                    "cancelled native artifact evidence": lambda: (cancel_dir/"artifacts/evidence/provider.jsonl").write_text("{}\n"),
                    "cancelled missing required proof": lambda: (telemetry/"provider.jsonl").unlink(),
                    "cancelled durable receipt": lambda: put(durable/"result.json",{"status":"submitted"}),
                    "cancelled unanswered artifact": lambda: put(cancel_dir/"artifacts/evidence/result.json",{"status":"unanswered"}),
                    "failed trial durable receipt": lambda: put(failed_durable/"result.json",{"status":"submitted"}),
                    "cancelled invalid timing": lambda: put(cancel_path,cancellation|{"started_at":"2026-12-25T01:24:00Z"}),
                    "cancelled before previous trial end": lambda: put(cancel_path,cancellation|{"finished_at":"2026-12-25T01:24:00Z"}),
                    "resource coverage hole": lambda: put(other/"resources.json",resources|{"trials":{"case-002__failed":resources["trials"]["case-002__failed"]}}),
                    "native fabricated finish": lambda: put(other/"result.json",stamp|{"finished_at":"2026-12-25T01:26:00Z","stats":cancel_stats}),
                    "ambiguous launch": lambda: bad_log(serial_log.replace(log.splitlines()[0],log.splitlines()[0]+"\n"+log.splitlines()[0],1)),
                    "intervening other launch": lambda: bad_log(serial_log.replace("2026-12-25T01:26:00Z STOP",f"2026-12-25T01:25:04Z LAUNCH zero another-profile source={commit}\n2026-12-25T01:26:00Z STOP")),
                    "unrelated stop": lambda: bad_log(serial_log.replace(f"STOP zero {label}", "STOP zero another-profile")),
                    "stop before cancellation ended": lambda: bad_log(serial_log.replace("01:26:00Z","01:25:02Z")),
                    "unexpected extra stop": lambda: bad_log(serial_log + f"2026-12-25T01:41:00Z STOP zero {label} exit=1; preserve native evidence\n"),
                }
                for case, mutate in canceled_mutations.items():
                    with self.subTest(case=case):
                        canceled_restore()
                        mutate()
                        with self.assertRaises(ValueError):
                            q4.actual_peer_overlap(job,actual)
                canceled_restore()
                with self.assertRaises(ValueError):
                    q4.public_peer_overlap([proof|{"cancelled_preagent_successor":"private-invalid-name"}])


class TaskCohort(unittest.TestCase):
    modeling="copy_trading_modeling"
    zero="copy_trading_zeroshot"

    def test_task_sizes_and_pending_500_qualification(self):
        m=q4.DESIGN["conditions"][self.modeling]
        z=q4.DESIGN["conditions"][self.zero]
        self.assertEqual((m["size"],m["fit_seconds"],m["shared_live_seconds"]), (500,1800,15000))
        self.assertEqual((z["size"],z["case_timeout_seconds"]), (200,300))
        commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=q4.ROOT,text=True).strip()
        mplan={"commit":commit,"task_instruction_version":m["task_instruction_version"],
               "task_instruction_sha256":m["task_instruction_sha256"]}
        zplan={"commit":commit,"task_instruction_version":q4.DESIGN["task_instruction_version"],
               "task_instruction_sha256":z["task_instruction_sha256"]}
        q4.verify_prompt(self.zero,zplan)
        if m["minimum_execution_source_commit"] is None:
            self.assertIsNone(m["minimum_mcp_source_commit"])
            with self.assertRaisesRegex(ValueError,"not yet qualified"):
                q4.verify_prompt(self.modeling,mplan)
        else:
            self.assertIsNotNone(m["minimum_mcp_source_commit"])
            q4.verify_prompt(self.modeling,mplan)
        # Hypothetical test-only pending/future qualification: no receipt or
        # actual source qualification is created or claimed by the test.
        with patch.dict(m,{"minimum_execution_source_commit":None}):
            with self.assertRaisesRegex(ValueError,"not yet qualified"):
                q4.verify_prompt(self.modeling,mplan)
        with patch.dict(m,{"minimum_execution_source_commit":commit}):
            q4.verify_prompt(self.modeling,mplan)
            with self.assertRaisesRegex(ValueError,"frozen instruction"):
                q4.verify_prompt(self.modeling,mplan|{"task_instruction_sha256":"b0fde66298e4ea870af2029ab6ffeff1161f704f0912cade01b8ab89953bdf03"})

    def test_wrong_task_size_cannot_admit_historical_group(self):
        with TemporaryDirectory() as td:
            job=Path(td)
            for task,wrong_size in ((self.modeling,200),(self.zero,500)):
                config=q4.DESIGN["conditions"][task]["configurations"][0]
                put(job/"batch-plan.json",{"configuration":config,"synthetic":False,"seed":42,"size":wrong_size,"paper_sample":True})
                put(job/"batch-result.json",{})
                with self.assertRaisesRegex(ValueError,"Wrong real cohort"):
                    q4.freeze_identity(job,task,config)

    def test_versioned_parquet_proof_preserves_zeroshot_pin(self):
        model=q4.DESIGN["conditions"][self.modeling]
        zproof=q4.DESIGN["signal_metadata_proof_sha256"]
        mproof=model["signal_metadata_proof_sha256"]
        policy=q4.DESIGN["signal_identity_policy"]
        self.assertEqual(q4.design_value(self.zero,"signal_metadata_proof_sha256"),zproof)
        self.assertEqual(q4.design_value(self.zero,"dataset")["task"]["version"],1)
        self.assertEqual(model["dataset"]["task"]["version"],2)
        self.assertEqual(mproof,"4f367588460616b7f276da68ecbbdaa1fe8e46c8b282a2bd050093b1d97d7699")
        zero={"commit":"participant-source","mcp_image_source_commit":"actual-mcp-source",
              "signal_identity_policy":policy,"signal_metadata_proof_sha256":zproof}
        model_plan=zero|{"signal_metadata_proof_sha256":mproof,"dataset":model["dataset"]}
        with patch.object(q4,"source_bytes") as source:
            q4.verify_signal_metadata(self.modeling,model_plan,model_plan)
            source.assert_not_called() # No V2 private JSON/Git proof pack.
            with self.assertRaisesRegex(ValueError,"exact numbered task dataset"):
                q4.verify_signal_metadata(self.modeling,model_plan|{"dataset":q4.DESIGN["dataset"]},model_plan)
            with self.assertRaisesRegex(ValueError,"frozen task condition"):
                q4.verify_signal_metadata(self.modeling,model_plan,zero)
            with self.assertRaisesRegex(ValueError,"frozen task condition"):
                q4.verify_signal_metadata(self.zero,model_plan,model_plan)
        # Real historical V1 proof still bound to the immutable MCP Git bytes.
        with patch.object(q4,"source_bytes",return_value=b"wrong V1 proof"):
            with self.assertRaisesRegex(ValueError,"proof pack bytes differ"):
                q4.verify_signal_metadata(self.zero,zero,zero)
        self.assertEqual(q4.design_value(self.zero,"signal_metadata_proof_sha256"),zproof)

    def test_task_mount_exact_release_and_digest(self):
        shared=Path("shared")
        examples=Path("examples")
        from tasks.copy_trading_zeroshot import release
        m=q4.DESIGN["conditions"][self.modeling]
        def identity(v):
            d=q4.DESIGN["dataset"]
            return d|{"task":d["task"]|{"version":v}}
        with patch.object(q4,"dataset_identity",side_effect=identity), patch.object(release,"EXAMPLES_V2_SHA256",m["signal_metadata_proof_sha256"],create=True):
            for task,version in ((self.zero,1),(self.modeling,2)):
                with patch.object(q4,"verify_files",return_value=version) as verify:
                    self.assertEqual(q4.verify_task_mount(task,shared,examples),version)
                    verify.assert_called_once_with(shared,examples)
                with patch.object(q4,"verify_files",return_value=3-version):
                    with self.assertRaisesRegex(ValueError,"exact Q4 task release"):
                        q4.verify_task_mount(task,shared,examples)
            with patch.object(q4,"verify_files",return_value=2), patch.object(release,"EXAMPLES_V2_SHA256","wrong"):
                with self.assertRaisesRegex(ValueError,"full-file digest differs"):
                    q4.verify_task_mount(self.modeling,shared,examples)

    def test_actual_server_roster_admission_and_tamper_rejection(self):
        # Use the actual shared native verifier accepting the immutable
        # server-written roster and admission. This is not a new runner.
        for task in (self.zero,self.modeling):
            with self.subTest(task=task),TemporaryDirectory() as td:
                job=Path(td)
                zero=task==self.zero
                size=q4.design_value(task,"size")
                dataset=q4.design_value(task,"dataset")
                commit=q4.DESIGN.get("server_roster_source_commit") or subprocess.check_output(
                    ["git","rev-parse","HEAD"],cwd=q4.ROOT,text=True).strip()
                identity_key="queue_sha256" if zero else "ordered_identity_sha256"
                roster={"commit" if zero else "canonical_commit":commit,"seed":42,"size":size,
                        "paper_only" if zero else "paper_sample":True,"dataset":dataset,
                        identity_key:"b"*64,"cases":[{"ordinal":i} for i in range(1,size+1)]}
                roster_path=job/("private/roster.json" if zero else "private/roster/roster.json")
                evidence=job/"private/mcp-evidence"
                put(roster_path,roster)
                roster_hash=sha256(roster_path.read_bytes()).hexdigest()
                admission={"schema":"memebench-server-roster-v1","origin":"mcp-server","task":task,
                           "commit":commit,"seed":42,"size":size,"paper_sample":True,"dataset":dataset,
                           "roster_sha256":roster_hash,"ordered_identity_sha256":"b"*64,"identity_field":identity_key}
                put(evidence/"roster-admission.json",admission)
                put(evidence/"lane-config.json",{"MEME_ROSTER_ORIGIN":"server","MEME_ROSTER_COMMIT":commit})
                digest=sha256((evidence/"roster-admission.json").read_bytes()).hexdigest()
                plan={"commit":commit,"roster_origin":"mcp-server","roster_sha256":roster_hash,
                      "dataset":dataset,"server_roster_admission_sha256":digest}
                receipt={"server_roster_admission_sha256":digest}
                self.assertEqual(q4.verify_server_roster(task,job,plan,receipt,roster),
                                 {"roster_origin":"mcp-server","server_roster_admission_sha256":digest})
                with self.assertRaisesRegex(ValueError,"admission or input dataset differs"):
                    q4.verify_server_roster(task,job,plan,receipt|{"server_roster_admission_sha256":"bad"},roster)
                with self.assertRaisesRegex(ValueError,"Missing actual MCP server"):
                    q4.verify_server_roster(task,job,plan|{"roster_origin":None},receipt,roster)
                put(evidence/"roster-admission.json",admission|{"size":size+1})
                with self.assertRaisesRegex(ValueError,"admission digest or cohort changed"):
                    q4.verify_server_roster(task,job,plan,receipt,roster)

    def test_exact_modeling_roster_and_reference(self):
        m=q4.DESIGN["conditions"][self.modeling]
        roster={k:m[k] for k in ("size","fit_seconds","shared_live_seconds","ordered_identity_sha256","cutoff")}
        roster.update(seed=42,paper_sample=True)
        plan=dict(roster);receipt={"cutoff":roster["cutoff"]}
        q4.verify_modeling_roster_condition(plan,receipt,roster)
        for wrong in ({"ordered_identity_sha256":"wrong"},{"size":200},{"shared_live_seconds":6000},{"cutoff":"wrong"}):
            with self.assertRaisesRegex(ValueError,"cutoff/roster"):
                q4.verify_modeling_roster_condition(plan|wrong,receipt,roster|wrong)
        expected=m["all_follow_reference"]
        q4.verify_all_follow_reference(self.modeling,expected)
        with self.assertRaisesRegex(ValueError,"all-follow replay differs"):
            q4.verify_all_follow_reference(self.modeling,expected|{"realized_pnl_usd":53.48731828352951})

    def test_500_live_clock_and_per_signal_receipts(self):
        m=q4.DESIGN["conditions"][self.modeling]
        commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=q4.ROOT,text=True).strip()
        plan={"commit":commit,"configuration":m["configurations"][0],
              "history_policy":m["history_policy"],"history_pagination_policy":m["history_pagination_policy"]}
        cases=[{"ordinal":i,"signal_time":f"time-{i}","signal_block":i} for i in range(1,501)]
        timings=[{"ordinal":c["ordinal"],"history_cutoff":c["signal_time"],
                 "history_before_block":c["signal_block"],"durable_ns":10**9+c["ordinal"]*10**6} for c in cases]
        receipt={"history_policy":m["history_policy"],"history_pagination_policy":m["history_pagination_policy"],
                 "history_final_cutoff":"time-500","history_final_before_block":500,
                 "fit_elapsed_ns":10**9,"live_elapsed_ns":500*10**6,
                 "fit_limit_seconds":1800,"shared_live_limit_seconds":15000,"fit_transition":"sealed"}
        with TemporaryDirectory() as td:
            job=Path(td)
            p=job/"private/mcp-evidence/accepted-times.jsonl";p.parent.mkdir(parents=True)
            p.write_text("".join(json.dumps(t)+"\n" for t in timings))
            put(job/"private/mcp-evidence/progress.json",{"phase":"complete","submitted":500,"fit_transition":"sealed",
                "fit_start_ns":0,"live_start_ns":10**9,"live_deadline_ns":10**9+15000*10**9})
            q4.verify_modeling_history(job,plan,receipt,{"cases":cases})
            with self.assertRaisesRegex(ValueError,"fit/live time budget"):
                q4.verify_modeling_history(job,plan,receipt|{"shared_live_limit_seconds":6000},{"cases":cases})
            p.write_text("".join(json.dumps(t)+"\n" for t in timings[:200]))
            with self.assertRaisesRegex(ValueError,"Incomplete dynamic history"):
                q4.verify_modeling_history(job,plan,receipt,{"cases":cases[:200]})


class FollowOverlap(unittest.TestCase):
    @staticmethod
    def ledger(follows, missing=None):
        missing = missing or {}
        return [{"follow": i in follows, "status": missing.get(i, "answered")} for i in range(200)]

    def test_disjoint_follows_despite_high_overall_agreement(self):
        a=self.ledger(set(range(5)))
        b=self.ledger(set(range(5,10)))
        for answered_only in (False, True):
            self.assertEqual(q4.paired(a,b,answered_only),
                             {"n":200,"agreement":190,"agreement_rate_pct":95,
                              "follow_to_skip":5,"skip_to_follow":5,
                              "both_follow":0,"either_follow":10,"follow_intersection_over_union":0})

    def test_exact_follow_overlap(self):
        a=self.ledger(set(range(5)))
        for answered_only in (False, True):
            p=q4.paired(a,a,answered_only)
            self.assertEqual((p["agreement"],p["both_follow"],p["either_follow"],p["follow_intersection_over_union"]),
                             (200,5,5,1))

    def test_no_follows_have_undefined_overlap(self):
        a=self.ledger(set())
        for answered_only in (False, True):
            p=q4.paired(a,a,answered_only)
            self.assertEqual((p["agreement"],p["both_follow"],p["either_follow"],p["follow_intersection_over_union"]),
                             (200,0,0,None))

    def test_answered_only_recomputes_overlap_after_missing_answers(self):
        a=self.ledger(set(range(5)),{6:"no_answer"})
        b=self.ledger(set(range(2,7)),{0:"timeout"})
        all_actions=q4.paired(a,b)
        answered=q4.paired(a,b,True)
        self.assertEqual((all_actions["n"],all_actions["both_follow"],all_actions["either_follow"]),
                         (200,3,7))
        self.assertAlmostEqual(all_actions["follow_intersection_over_union"],3/7)
        self.assertEqual((answered["n"],answered["both_follow"],answered["either_follow"]),
                         (198,3,5))
        self.assertAlmostEqual(answered["follow_intersection_over_union"],3/5)
        self.assertEqual((answered["follow_to_skip"],answered["skip_to_follow"]),(1,1))
        # No matched answered follow: undefined, even if both ledgers followed.
        c=self.ledger({0},{1:"no_answer"})
        d=self.ledger({1},{0:"timeout"})
        self.assertIsNone(q4.paired(c,d,True)["follow_intersection_over_union"])


if __name__ == "__main__":
    unittest.main()
