"""Q4-only offline admission regressions; no models, release or Docker calls."""
import importlib.util
import json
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
    def test_frozen_code_and_images_remain_strict(self):
        identity = {"source_sha256": "source", "mcp_source_sha256": "mcp", "agent_image_id": "image",
                    "evidence_projection": "full", "commit": "commit-a", "roster_sha256": "document-a"}
        runs = [{"identity": identity | {"commit": f"commit-{i}", "roster_sha256": f"document-{i}"},
                 "cases": ["same case"]} for i in range(3)]
        keys = ("source_sha256", "mcp_source_sha256", "agent_image_id", "evidence_projection")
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
                    "MEME_SEED":"42", "MEME_SIZE":"200", "MEME_PAPER_SAMPLE":"1", "MEME_ROSTER_SHA256":"roster",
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
            put(job/"private/mcp-evidence/lane-config.json", lane)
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
