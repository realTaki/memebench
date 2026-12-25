"""No-model server-authoritative admission and shared-lane parameter checks."""
import json
from hashlib import sha256
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tasks._harbor.server_roster import bootstrap_roster, read_admission
from tasks.copy_trading_zeroshot.harbor_batch import atomic_json

COMMIT = "a" * 40
ROOT = Path(__file__).resolve().parents[2]


class ServerRosterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.roster = self.root / "roster"
        self.evidence = self.root / "evidence"
        self.roster.mkdir()
        self.evidence.mkdir()

    def tearDown(self):
        self.temp.cleanup()

    def config(self, seed, size, paper):
        return {
            "MEME_INPUT_MODE": "local-release",
            "MEME_ROSTER_ORIGIN": "server",
            "MEME_ROSTER_COMMIT": COMMIT,
            "MEME_ROSTER_SHA256": "",
            "MEME_SEED": str(seed),
            "MEME_SIZE": str(size),
            "MEME_PAPER_SAMPLE": str(int(paper)),
            "MEME_ROSTER": str(self.roster),
            "MEME_JOB_EVIDENCE": str(self.evidence),
        }

    def doc(self, zero, seed, size, paper):
        cases = [{"item" if zero else "ordinal": i,
                  "row_group": 0, "offset": i-1} for i in range(1, size+1)]
        return {
            "commit" if zero else "canonical_commit": COMMIT,
            "paper_only" if zero else "paper_sample": paper,
            "seed": seed, "size": size, "cases": cases,
            "dataset": {"ref": "fixture-only", "version": 1,
                        "task": {"ref": "fixture-only", "version": 2}},
            "queue_sha256" if zero else "ordered_identity_sha256":
                sha256(json.dumps(cases).encode()).hexdigest(),
        }

    def check_one(self, zero, seed, size, paper):
        task = "copy_trading_zeroshot" if zero else "copy_trading_modeling"
        sampler = ("tasks.copy_trading_zeroshot.harbor_batch.preflight" if zero
                   else "tasks.copy_trading_modeling.seeded_roster.roster_doc")
        shared, examples = self.root / "shared", self.root / "examples"
        env = self.config(seed, size, paper)
        doc = self.doc(zero, seed, size, paper)
        with patch(sampler, return_value=doc) as invoke:
            proof = bootstrap_roster(env, task, shared, examples, self.roster, self.evidence)
            if zero:
                invoke.assert_called_once_with(shared, examples, COMMIT, seed, size, paper)
            else:
                invoke.assert_called_once_with(shared, examples, seed, size, COMMIT, paper)
            manifest = (self.roster / "roster.json").read_bytes()
            proof_bytes = (self.evidence / "roster-admission.json").read_bytes()
            self.assertEqual(json.loads(manifest), doc)
            self.assertEqual(json.loads(proof_bytes), proof)
            self.assertEqual(proof["origin"], "mcp-server")
            self.assertEqual(proof["roster_sha256"], sha256(manifest).hexdigest())
            self.assertEqual(env["MEME_SERVER_ROSTER_ADMISSION_SHA256"], sha256(proof_bytes).hexdigest())
            self.assertEqual((self.roster / "roster.json").stat().st_mode & 0o777, 0o600)
            # Host reads only the receipt, and an actual fresh process can
            # resume the exact server manifest without repeating sampling.
            host = self.config(seed, size, paper)
            self.assertEqual(read_admission(host, task), proof)
            restart = self.config(seed, size, paper)
            self.assertEqual(bootstrap_roster(restart, task, shared, examples, self.roster, self.evidence), proof)
            invoke.assert_called_once()
            self.assertEqual((self.roster / "roster.json").read_bytes(), manifest)
            self.assertEqual((self.evidence / "roster-admission.json").read_bytes(), proof_bytes)
            self.assertEqual(host["MEME_ROSTER_SHA256"], restart["MEME_ROSTER_SHA256"])
            with self.assertRaises(ValueError):
                read_admission(self.config(seed + 1, size, paper), task)
            with self.assertRaises(ValueError):
                read_admission(self.config(seed, size, not paper), task)
            # A changed row binding breaks the server's sealed hash even
            # though the owner-private cohort fields are unchanged.
            doc["cases"][0]["offset"] += 1000
            atomic_json(self.roster / "roster.json", doc)
            with self.assertRaises(ValueError):
                read_admission(host, task)
            with self.assertRaises(ValueError):
                bootstrap_roster(restart, task, shared, examples, self.roster, self.evidence)
            invoke.assert_called_once()

    def test_zeroshot_admission_and_resume(self):
        self.check_one(True, 42, 200, True)

    def test_final_reconcile_binds_exact_server_proof(self):
        from tasks.copy_trading_zeroshot.harbor_batch import verified_server_admission
        job=self.root/"job";private=job/"private";private.mkdir(parents=True)
        evidence=private/"mcp-evidence";evidence.mkdir()
        env=self.config(42,200,True)
        doc=self.doc(True,42,200,True)
        with patch("tasks.copy_trading_zeroshot.harbor_batch.preflight",return_value=doc):
            bootstrap_roster(env,"copy_trading_zeroshot",self.root,self.root,private,evidence)
        plan={"roster_origin":"mcp-server","dataset":doc["dataset"],
              "roster_sha256":env["MEME_ROSTER_SHA256"],
              "server_roster_admission_sha256":env["MEME_SERVER_ROSTER_ADMISSION_SHA256"]}
        self.assertEqual(verified_server_admission(job,doc,plan),plan["server_roster_admission_sha256"])
        for tampered in ({**plan,"server_roster_admission_sha256":"0"*64},{**plan,"dataset":{}},
                         {**plan,"roster_origin":"legacy"}):
            with self.assertRaises(ValueError):verified_server_admission(job,doc,tampered)

    def test_modeling_admission_and_resume(self):
        self.check_one(False, 42, 500, True)

    def test_arbitrary_cohort(self):
        self.check_one(True, 73, 17, False)

    def test_legacy_host_read_is_unchanged(self):
        self.assertIsNone(read_admission({"MEME_ROSTER_SHA256": "legacy"}, "copy_trading_zeroshot"))

    def test_partial_manifest_does_not_redraw(self):
        task = "copy_trading_zeroshot"
        env = self.config(42, 200, True)
        atomic_json(self.roster / "roster.json", self.doc(True, 42, 200, True))
        with patch("tasks.copy_trading_zeroshot.harbor_batch.preflight") as sample:
            with self.assertRaises(ValueError):
                bootstrap_roster(env, task, self.root, self.root, self.roster, self.evidence)
            sample.assert_not_called()


class SharedLaneArguments(unittest.TestCase):
    """Run only the existing coordinator's argument path with invented stubs.

    No dataset reads, Docker, Harbor, provider credentials or model calls.
    """
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        src = self.root / "tasks/_harbor"
        src.mkdir(parents=True)
        self.script = src / "run_shared.sh"
        shutil.copy2(ROOT / "tasks/_harbor/run_shared.sh", self.script)
        self.examples = self.root / "examples"
        self.modeling = self.root / "modeling-examples"
        self.shared = self.root / "shared"
        for p in (self.examples, self.modeling, self.shared):
            p.mkdir()
        self.bin = self.root / "bin"
        self.bin.mkdir()
        git = self.bin / "git"
        git.write_text("#!/bin/sh\ncase \"$1\" in rev-parse) echo "+COMMIT+" ;; diff) exit 0 ;; *) exit 99 ;; esac\n")
        git.chmod(0o755)
        docker = self.bin / "docker"
        docker.write_text("#!/bin/sh\nexit 90\n")
        docker.chmod(0o755)
        self.env = dict(os.environ, PATH=str(self.bin)+":"+os.environ["PATH"])
        self.zero = self.entry("copy_trading_zeroshot")
        self.model = self.entry("copy_trading_modeling")

    def tearDown(self):
        self.temp.cleanup()

    def entry(self, task):
        entry = self.root / "benchmarks" / task / "simple+fixture"
        entry.mkdir(parents=True)
        (entry / "config.json").write_text("{}\n")
        run = entry / "run.sh"
        run.write_text("""#!/bin/bash
set -eu
declare -a args=("$@")
while (($#)); do
  if [[ "$1" == --jobs-dir ]]; then
    mkdir -p "$2"
    printf '%s\n' "${args[@]}" > "$2/received"
    printf '%s\n' "$MEME_SHARED_MCP_COMMON_EXAMPLES" "$MEME_SHARED_MCP_MODELING_EXAMPLES" > "$2/mounts"
    exit 0
  fi
  shift
done
exit 1
""")
        run.chmod(0o755)
        return entry

    def dispatch(self, *args):
        job = self.root / "job"
        cmd = ["bash", str(self.script), "--jobs-dir", str(job), "--shared", str(self.shared),
               "--examples", str(self.examples), "--zero", str(self.zero),
               "--modeling", str(self.model), "--dry-run", *map(str, args)]
        proc = subprocess.run(cmd, cwd=self.root, env=self.env, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout+proc.stderr+(job/"status.log").read_text())
        def option(lane, key):
            a=(job/lane/"received").read_text().splitlines()
            return a[a.index(key)+1]
        return option, job

    def test_distinct_defaults_and_example_paths(self):
        opt, job = self.dispatch("--modeling-examples", self.modeling)
        self.assertEqual(opt("zero", "--size"), "200")
        self.assertEqual(opt("modeling", "--size"), "500")
        self.assertEqual(opt("zero", "--examples"), str(self.examples))
        self.assertEqual(opt("modeling", "--examples"), str(self.modeling))
        for lane in ("zero", "modeling"):
            self.assertEqual((job/lane/"mounts").read_text().splitlines(),
                             [str(self.examples), str(self.modeling)])

    def test_global_and_per_task_size_override(self):
        opt, _job=self.dispatch("--seed", "97", "--size", "17", "--modeling-size", "23")
        self.assertEqual(opt("zero", "--size"), "17")
        self.assertEqual(opt("modeling", "--size"), "23")
        self.assertEqual(opt("zero", "--seed"), "97")
        self.assertEqual(opt("modeling", "--seed"), "97")
        self.assertEqual(opt("modeling", "--examples"), str(self.examples))


class SharedLaneMounts(unittest.TestCase):
    """Exercise the actual shared-lane mount/config path with Docker mocked."""
    def check_mount(self, nested):
        from tasks._harbor.job_session import start_shared_lane
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shared, examples = root / "shared", root / "examples"
            modeling = shared / "tasks/copy_trading_v2" if nested else root / "modeling-examples"
            jobs = root / "jobs"
            evidence = jobs / "modeling-1/private/mcp-evidence"
            roster = evidence.parent / "roster"
            for path in (shared, examples, modeling, evidence, roster):
                path.mkdir(parents=True, exist_ok=True)
            env = {
                "MEME_SHARED_MCP_JOB_ROOT": str(jobs),
                "MEME_SHARED_MCP_NAME": "memebench-test-mcp",
                "MEME_SHARED_MCP_COMMON_EXAMPLES": str(examples),
                "MEME_SHARED_MCP_MODELING_EXAMPLES": str(modeling),
                "MEME_SHARED": str(shared), "MEME_EXAMPLES": str(modeling),
                "MEME_ROSTER": str(roster), "MEME_ROSTER_ORIGIN": "server",
                "MEME_ROSTER_COMMIT": COMMIT, "MEME_ROSTER_SHA256": "",
                "MEME_SEED": "42", "MEME_SIZE": "500", "MEME_PAPER_SAMPLE": "1",
                "MEME_INPUT_MODE": "local-release", "MEME_UID": "1000", "MEME_GID": "1000",
                "MEME_JOB_EVIDENCE": str(evidence),
            }
            calls = []
            job = "copy_trading_modeling-0123456789ab"
            def docker(*args, **kwargs):
                calls.append(args)
                if args[0] == "inspect":
                    return json.dumps([{"NetworkSettings": {"Networks": {
                        job+"-evidence": {"IPAddress": "172.18.0.2"}}}}])
                return ""
            with patch("tasks._harbor.job_session._docker", side_effect=docker), \
                 patch("tasks._harbor.job_session.subprocess.run", return_value=SimpleNamespace(returncode=1, stdout="")), \
                 patch("tasks._harbor.job_session.launch_lane"), \
                 patch("tasks._harbor.job_session.stop_lane"), \
                 patch("tasks._harbor.job_session.wait_lane"), \
                 patch("tasks._harbor.job_session.read_admission") as admit:
                with start_shared_lane(env, job, real=True, task="copy_trading_modeling"):
                    config = json.loads((evidence / "lane-config.json").read_text())
                    expected = "/input/shared/tasks/copy_trading_v2" if nested else "/input/modeling-examples"
                    self.assertEqual(config["MEME_MCP_EXAMPLES_DIR"], expected)
                    self.assertEqual(config["MEME_MCP_SHARED_DIR"], "/input/shared")
                    self.assertEqual(config["MEME_MCP_ROSTER_DIR"], "/jobs/modeling-1/private/roster")
                    self.assertEqual(config["MEME_ROSTER_ORIGIN"], "server")
                    self.assertEqual(config["MEME_ROSTER_COMMIT"], COMMIT)
                    self.assertEqual(config["MEME_SIZE"], "500")
                    admit.assert_called_once_with(env, "copy_trading_modeling")
            runs = [args for args in calls if args[0] == "run"]
            self.assertEqual(len(runs), 1)
            mounts = [args for args in runs[0] if isinstance(args, str) and args.startswith("type=bind,source=")]
            self.assertIn(f"type=bind,source={shared},target=/input/shared,readonly", mounts)
            self.assertIn(f"type=bind,source={examples},target=/input/examples,readonly", mounts)
            extra = f"type=bind,source={modeling},target=/input/modeling-examples,readonly"
            self.assertEqual(extra in mounts, not nested)

    def test_modeling_nested_shared_readonly_release(self):
        self.check_mount(True)

    def test_modeling_external_explicit_readonly_release(self):
        self.check_mount(False)


if __name__ == "__main__":
    unittest.main()
