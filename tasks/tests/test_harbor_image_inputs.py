"""Regression: the actual participant archive must exclude historical reports."""
import unittest
from pathlib import Path
import tempfile
import tomllib
from tasks._harbor.image_inputs import (participant_sources, native_agent_image_ref,
    ensure_source_agent_image, verify_source_agent_resources, SOURCE_FIELD)
from tasks._harbor.zeroshot_job import prepare


class ParticipantSources(unittest.TestCase):
    def test_benchmark_profiles_and_executable_source_only(self):
        z = "benchmarks/copy_trading_zeroshot/pi-agent-session+GPT-6-Luna-Medium/"
        m = "benchmarks/copy_trading_modeling/codex-sdk+GPT-6-Luna-Medium/"
        source = [
            z+"config.json", z+"adapter.mjs", z+"agent/run.sh", m+"adapter.mjs",
            "tasks/copy_trading_zeroshot/agent/topics.json", "package-lock.json",
        ]
        history = [
            z+"native-local-paper-seed42-200/results.json",
            z+"native-local-paper-seed42-200/run-summary.json",
            z+"historical/results.py", z+"summary.json", z+"agent/summary.json",
            m+"baseline.json", m+"reports/analysis.mjs",
        ]
        self.assertEqual(participant_sources(source+history), source)


class NativeImageBinding(unittest.TestCase):
    old_ref = "memebench-agent:simple"
    old_fp = "a"*64
    new_fp = "b"*64
    old_id = "sha256:"+"c"*64
    new_id = "sha256:"+"d"*64

    def setUp(self):
        self.refs = {self.old_ref: self.old_id}
        self.labels = {self.old_id: self.old_fp}
        self.builds = []
        self.tags = []

    def meta(self, ref, field):
        identity = self.refs.get(ref, ref if ref in self.labels else "")
        return identity if field == "{{.Id}}" else self.labels.get(identity, "") if field == SOURCE_FIELD else ""

    def build(self, args):
        self.builds.append(args)
        self.assertEqual(args[-2], "-t")
        self.refs[args[-1]] = self.new_id
        self.labels[self.new_id] = self.new_fp

    def tag(self, image_id, ref):
        self.tags.append((image_id, ref))
        self.assertNotIn(ref, self.refs)
        self.refs[ref] = image_id

    def ensure(self, fingerprint, required=None):
        ref = native_agent_image_ref(self.old_ref, fingerprint)
        return ensure_source_agent_image(ref, self.old_ref, fingerprint,
            meta=self.meta, build=self.build, tag=self.tag, required_id=required)

    def test_old_peer_alias_and_new_source_build_never_repoint_old(self):
        self.assertEqual(self.ensure(self.old_fp), self.old_id)
        self.assertEqual(self.ensure(self.new_fp), self.new_id)
        self.assertEqual(self.refs[self.old_ref], self.old_id)
        self.assertEqual(self.refs[native_agent_image_ref(self.old_ref, self.old_fp)], self.old_id)
        self.assertEqual(self.refs[native_agent_image_ref(self.old_ref, self.new_fp)], self.new_id)
        self.assertEqual(len(self.builds), 1)
        self.assertEqual(len(self.tags), 1)
        self.assertEqual(self.ensure(self.new_fp), self.new_id)
        self.assertEqual(len(self.builds), 1)

    def test_conflicting_source_tag_rejected_without_mutation(self):
        ref = native_agent_image_ref(self.old_ref, self.new_fp)
        self.refs[ref] = self.old_id
        with self.assertRaisesRegex(ValueError, "identity mismatch"):
            self.ensure(self.new_fp)
        self.assertEqual((self.builds, self.tags), ([], []))

    def test_legacy_and_reviewed_recovery_keep_existing_route(self):
        self.assertEqual(native_agent_image_ref(self.old_ref, self.new_fp, prior={}), self.old_ref)
        historic = "memebench-agent:simple-luna-recovery-86859c78"
        self.assertEqual(native_agent_image_ref(historic, self.new_fp, prior={}, reviewed=True), historic)

    def test_new_resume_requires_same_ref_fingerprint_and_actual_id(self):
        ref = native_agent_image_ref(self.old_ref, self.new_fp)
        prior = {"agent_image_ref":ref, "agent_source_sha256":self.new_fp, "agent_image_id":self.new_id}
        self.assertEqual(native_agent_image_ref(self.old_ref, self.new_fp, prior=prior), ref)
        with self.assertRaises(ValueError):
            native_agent_image_ref(self.old_ref, self.old_fp, prior=prior)
        with self.assertRaisesRegex(ValueError, "retained image"):
            self.ensure(self.new_fp, self.new_id)
        self.assertEqual((self.builds, self.tags), ([], []))
        self.ensure(self.new_fp)
        self.assertEqual(self.ensure(self.new_fp, self.new_id), self.new_id)
        with self.assertRaisesRegex(ValueError, "identity mismatch"):
            self.ensure(self.new_fp, self.old_id)

    def test_source_ref_is_real_ordinary_harbor_descriptor(self):
        with tempfile.TemporaryDirectory() as d:
            template = Path(__file__).resolve().parents[1]/"copy_trading_zeroshot"/"harbor"
            old = Path(d)/"old"
            new = Path(d)/"new"
            ref = native_agent_image_ref(self.old_ref, self.new_fp)
            args = [1, 2]
            a = prepare(template, old, args, provider=True, persistent=True, agent_image=self.old_ref)
            b = prepare(template, new, args, provider=True, persistent=True, agent_image=ref)
            for previous, current in zip(a["cases"], b["cases"]):
                x, y = previous["sha256"], current["sha256"]
                self.assertEqual({k:v for k,v in x.items() if k!="task.toml"},
                                 {k:v for k,v in y.items() if k!="task.toml"})
                path = current["task"]
                old_text = (old/path/"task.toml").read_text()
                new_text = (new/path/"task.toml").read_text()
                self.assertEqual(old_text.replace(self.old_ref, ref), new_text)
                self.assertEqual(tomllib.loads(new_text)["environment"]["docker_image"], ref)
                self.assertEqual(current["timeout_sec"], 300)

    def test_observed_trial_image_is_verified(self):
        good = {"main":{"image_id":self.new_id}}
        verify_source_agent_resources({"services":good}, self.new_id)
        verify_source_agent_resources({"trials":{"1":good,"2":good}}, self.new_id)
        with self.assertRaisesRegex(ValueError,"image differs"):
            verify_source_agent_resources({"trials":{"1":good,"2":{"main":{"image_id":self.old_id}}}}, self.new_id)
        with self.assertRaises(ValueError):
            verify_source_agent_resources({"trials":{}}, self.new_id)


if __name__ == "__main__":
    unittest.main()
