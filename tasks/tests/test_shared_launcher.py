"""Exercise actual shared queue/adoption shell logic with invented local entries.
No Docker daemon, data release, credentials or model calls.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "_harbor/run_shared.sh"


class SharedLauncher(unittest.TestCase):
    def test_registered_modeling_and_zero_server_roster_qualification(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            launch = root / "tasks/_harbor/run_shared.sh"
            launch.parent.mkdir(parents=True)
            shutil.copy2(SOURCE, launch)
            entry = root / "experiments/Q1-mcp-ablation/no-name-symbol"
            (entry / "modeling").mkdir(parents=True)
            for task, count, profile in (
                ("copy_trading_zeroshot", 200, entry / "config.json"),
                ("copy_trading_modeling", 500, entry / "modeling/config.json"),
            ):
                benchmark = root / "benchmarks" / task / "example/config.json"
                benchmark.parent.mkdir(parents=True)
                benchmark.write_text("{}\n")
                prompt = root / "tasks" / task / "harbor/instruction.md"
                prompt.parent.mkdir(parents=True)
                prompt.write_text("invented fixture\n")
                profile.write_text(json.dumps({"count": count,
                    "benchmark_config": str(benchmark.relative_to(root))}))
            script = entry / "run.sh"
            script.write_text('#!/bin/bash\nset -eu\nprintf "%s\n" "$*" >> "$MOCK_LOG"\n')
            script.chmod(0o755)
            mock = root / "bin"
            mock.mkdir()
            docker = mock / "docker"
            docker.write_text('#!/bin/bash\nset -eu\nprintf "%s\n" "$*" >> "$MOCK_DOCKER_LOG"\n')
            docker.chmod(0o755)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            subprocess.run(["git", "-C", str(root), "add", "."], check=True)
            subprocess.run(["git", "-C", str(root), "-c", "user.name=fixture",
                            "-c", "user.email=fixture@example.invalid", "commit", "-qm", "fixture"], check=True)
            log = root / "calls.log"
            docker_log = root / "docker.log"
            env = dict(os.environ, PATH=str(mock) + ":" + os.environ["PATH"],
                       MOCK_LOG=str(log), MOCK_DOCKER_LOG=str(docker_log))
            common = ["--shared", str(root), "--examples", str(root),
                      "--zero", str(entry), "--modeling", str(entry),
                      "--seed", "42", "--zero-size", "200", "--modeling-size", "500",
                      "--paper-sample"]
            # Qualification is forbidden without dry-run, including registered arms.
            self.assertNotEqual(subprocess.run([str(launch), "--jobs-dir", str(root / "invalid"),
                                                *common, "--qualify-server-roster"],
                                               env=env, capture_output=True).returncode, 0)
            self.assertFalse(log.exists())
            # Regular dry-run must not accidentally start the server-only qualifier.
            dry = root / "dry"
            subprocess.run([str(launch), "--jobs-dir", str(dry), *common, "--dry-run"],
                           env=env, check=True, timeout=10)
            self.assertEqual(len(log.read_text().splitlines()), 2)
            self.assertTrue(all("--dry-run" in line and "--qualify-server-roster" not in line
                                for line in log.read_text().splitlines()))
            self.assertFalse(docker_log.exists())
            log.unlink()
            qualified = root / "qualified"
            subprocess.run([str(launch), "--jobs-dir", str(qualified), *common, "--dry-run",
                            "--qualify-server-roster"], env=env, check=True, timeout=10)
            lines = log.read_text().splitlines()
            self.assertEqual(len(lines), 2)
            self.assertTrue(all("--dry-run" in l and "--qualify-server-roster" in l for l in lines))
            self.assertTrue(any("--task copy_trading_zeroshot" in l for l in lines))
            self.assertTrue(any("--task copy_trading_modeling" in l for l in lines))
            shared = (qualified / "status.log").read_text().split("shared=", 1)[1].split()[0]
            self.assertEqual(docker_log.read_text().splitlines(),
                             [f"rm -f {shared}", f"network rm {shared}-anchor"])
            self.assertIn("END zero=0 modeling=0", (qualified / "status.log").read_text())
            # Explicit size mismatches do not reach the registered launcher.
            log.unlink()
            bad = root / "wrong-size"
            mismatch = common.copy()
            mismatch[mismatch.index("--modeling-size") + 1] = "200"
            self.assertNotEqual(subprocess.run([str(launch), "--jobs-dir", str(bad), *mismatch,
                                                "--dry-run", "--qualify-server-roster"],
                                               env=env, timeout=10).returncode, 0)
            self.assertFalse(any("--task copy_trading_modeling" in l
                                 for l in log.read_text().splitlines()))

    def test_explicit_q1_projection_single_fresh_lane(self):
        # This is a CLI plumbing fixture only: no source task, Docker or model calls.
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            launch = root / "tasks/_harbor/run_shared.sh"
            launch.parent.mkdir(parents=True)
            shutil.copy2(SOURCE, launch)
            entries = {}
            for lane, task, count in (("zero", "copy_trading_zeroshot", 200),
                                      ("modeling", "copy_trading_modeling", 500)):
                for harness in ("pi-agent-session", "codex-sdk"):
                    entry = root / "benchmarks" / task / harness
                    entry.mkdir(parents=True)
                    entries[lane, harness] = entry
                    (entry / "config.json").write_text("{}\n")
                    script = entry / "run.sh"
                    script.write_text('#!/bin/bash\nset -eu\nprintf "%s\\n" "$*" >> "$MOCK_LOG"\n')
                    script.chmod(0o755)
                prompt = root / "tasks" / task / "harbor/instruction.md"
                prompt.parent.mkdir(parents=True)
                prompt.write_text("invented fixture\n")
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            subprocess.run(["git", "-C", str(root), "add", "."], check=True)
            subprocess.run(["git", "-C", str(root), "-c", "user.name=fixture",
                            "-c", "user.email=fixture@example.invalid", "commit", "-qm", "fixture"], check=True)
            log = root / "calls.log"
            env = dict(os.environ, MOCK_LOG=str(log))
            common = ["--shared", str(root), "--examples", str(root), "--paper-sample", "--dry-run"]
            for (lane, harness), entry in entries.items():
                prefix = [str(launch), "--" + lane, str(entry), *common]
                subprocess.run([*prefix, "--jobs-dir", str(root / f"default-{lane}-{harness}")],
                               env=env, check=True, timeout=10)
                original = log.read_text().splitlines()[-1]
                self.assertNotIn("--evidence-projection", original)
                for arm in ("full", "no-name-symbol", "no-comments", "no-derived-finance", "no-basic-metadata"):
                    subprocess.run([*prefix, "--jobs-dir", str(root / f"{lane}-{harness}-{arm}"),
                                    "--evidence-projection", arm], env=env, check=True, timeout=10)
                    actual = log.read_text().splitlines()[-1]
                    self.assertEqual(actual.count("--evidence-projection"), 1)
                    self.assertIn(f"--evidence-projection {arm}", actual)
                    self.assertIn("--size 200" if lane == "zero" else "--size 500", actual)
            base = [str(launch), "--jobs-dir", str(root / "reject"),
                    "--zero", str(entries["zero", "pi-agent-session"]), *common]
            n = len(log.read_text().splitlines())
            rejected = [
                ["--evidence-projection", "fake"],
                ["--evidence-projection", "full", "--evidence-projection", "no-comments"],
                ["--evidence-projection", "no-comments", "--seed", "41"],
                ["--evidence-projection", "no-comments", "--no-paper-sample"],
                ["--evidence-projection", "no-comments", "--zero-size", "500"],
                ["--evidence-projection", "no-comments", "--modeling", str(entries["modeling", "pi-agent-session"])],
                ["--evidence-projection", "no-comments", "--zero-peer", str(entries["zero", "codex-sdk"])],
                ["--evidence-projection", "no-comments", "--zero-resume", str(root)],
            ]
            for args in rejected:
                self.assertNotEqual(subprocess.run([*base,*args],env=env,capture_output=True).returncode,0,args)
            self.assertEqual(len(log.read_text().splitlines()), n)

    def test_single_lane_then_adopt_peer(self):
        self.check_adoption("modeling", "zero")

    def test_adopt_primary_zero_then_zero_peer(self):
        self.check_adoption("zero", "zero-peer")

    def test_adopt_zero_peer_then_primary_zero(self):
        self.check_adoption("zero-peer", "zero")

    def check_adoption(self, old_lane, new_lane):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            launch = root / "tasks/_harbor/run_shared.sh"
            launch.parent.mkdir(parents=True)
            shutil.copy2(SOURCE, launch)
            entries = {}
            for lane in ("zero", "modeling"):
                task = "copy_trading_" + ("zeroshot" if lane == "zero" else lane)
                instructions = root / "tasks" / task / "harbor/instruction.md"
                instructions.parent.mkdir(parents=True)
                instructions.write_text("invented fixture\n")
                entry = root / "benchmarks" / task / "example"
                entry.mkdir(parents=True)
                entries[lane] = entry
                (entry / "config.json").write_text("{}\n")
                script = entry / "run.sh"
                script.write_text(
                    "#!/bin/bash\nset -eu\n"
                    'while (($#)); do if [[ "$1" == --jobs-dir ]]; then lane=$(basename "$2"); break; fi; shift; done\n'
                    'printf "%s\\n" "$lane:$MEME_SHARED_MCP_NAME" >> "$MOCK_LOG"\n'
                    'if [[ "$lane" == "$MOCK_HOLD_LANE" ]]; then while [[ ! -e "$MOCK_RELEASE" ]]; do sleep .05; done; fi\n')
                script.chmod(0o755)
            entries["zero-peer"] = entries["zero"]
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            subprocess.run(["git", "-C", str(root), "add", "."], check=True)
            subprocess.run(["git", "-C", str(root), "-c", "user.name=fixture",
                            "-c", "user.email=fixture@example.invalid", "commit", "-qm", "fixture"], check=True)
            source = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
            mock = root / "bin"
            mock.mkdir()
            docker = mock / "docker"
            docker.write_text('#!/bin/bash\nset -eu\n'
                              'if [[ "$1" == inspect ]]; then printf "%s\\n" "$MOCK_JOB_ROOT"; '
                              'else printf "%s\\n" "$*" >> "$MOCK_DOCKER_LOG"; fi\n')
            docker.chmod(0o755)
            job = root / "jobs"
            log = root / "calls.log"
            docker_log = root / "docker.log"
            release = root / "release"
            env = dict(os.environ, PATH=str(mock) + ":" + os.environ["PATH"],
                       MOCK_JOB_ROOT=str(job), MOCK_LOG=str(log), MOCK_DOCKER_LOG=str(docker_log),
                       MOCK_RELEASE=str(release), MOCK_HOLD_LANE=old_lane)
            common = ["--jobs-dir", str(job), "--shared", str(root), "--examples", str(root)]
            self.assertNotEqual(subprocess.run([str(launch), *common], env=env,
                                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode, 0)
            # A fresh arbitrary image-source override is not a general
            # recovery mechanism: only the exact operator-reviewed solo job.
            self.assertNotEqual(subprocess.run([str(launch), *common, "--zero", str(entries["zero"]),
                                               "--shared-image-source", source], env=env,
                                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode, 0)
            for conflicting in (["--modeling", str(entries["modeling"]), "--zero-peer", str(entries["zero"])],
                                ["--zero-peer", str(entries["zero"]), "--shared-image-source", source]):
                self.assertNotEqual(subprocess.run([str(launch), *common, *conflicting], env=env,
                                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode, 0)
            # A fresh two-ZeroShot queue uses distinct output roots even when
            # both lanes run the exact same registered entry.
            if old_lane == "zero":
                fresh = root / "fresh"
                fresh_env = dict(env, MOCK_HOLD_LANE="")
                self.assertEqual(subprocess.run([str(launch), "--jobs-dir", str(fresh),
                                                 "--shared", str(root), "--examples", str(root),
                                                 "--zero", str(entries["zero"]), "--zero-peer", str(entries["zero"]),
                                                 "--dry-run"], env=fresh_env, timeout=10).returncode, 0)
                self.assertEqual(sorted(row.split(":")[0] for row in log.read_text().splitlines()),
                                 ["zero", "zero-peer"])
                self.assertEqual(len({row.split(":")[1] for row in log.read_text().splitlines()}), 1)
                self.assertTrue((fresh / "zero.queue.pid").is_file())
                self.assertTrue((fresh / "zero-peer.queue.pid").is_file())
                self.assertIn("END zero=0 zero-peer=0", (fresh / "status.log").read_text())
                self.assertFalse(docker_log.exists())
                log.unlink()
            old = subprocess.Popen([str(launch), *common, "--"+old_lane, str(entries[old_lane])],
                                   env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            new = None
            try:
                end = time.monotonic() + 5
                while time.monotonic() < end:
                    if (job / f"{old_lane}.active.pid").is_file() and log.is_file():
                        break
                    time.sleep(.02)
                active = int((job / f"{old_lane}.active.pid").read_text())
                peer = int((job / f"{old_lane}.queue.pid").read_text())
                shared = (job / "status.log").read_text().split("shared=", 1)[1].split()[0]
                self.assertEqual(log.read_text().splitlines(), [f"{old_lane}:{shared}"])
                self.assertFalse((job / f"{new_lane}.active.pid").exists())
                # Retire only the idle owner; the actual existing peer and its
                # child continue exactly as in a production lane handoff.
                old.kill(); old.wait(5)
                new = subprocess.Popen([str(launch), *common, "--adopt-"+old_lane+"-pid", str(peer),
                                        "--shared-name", shared, "--shared-image-source", source,
                                        "--"+new_lane, str(entries[new_lane])], env=env,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                end = time.monotonic() + 5
                while time.monotonic() < end and log.read_text().splitlines() != [f"{old_lane}:{shared}", f"{new_lane}:{shared}"]:
                    time.sleep(.02)
                self.assertEqual(log.read_text().splitlines(), [f"{old_lane}:{shared}", f"{new_lane}:{shared}"])
                self.assertEqual(int((job / f"{old_lane}.active.pid").read_text()), active)
                self.assertFalse(docker_log.exists())
                release.touch()
                self.assertEqual(new.wait(12), 0)
                self.assertEqual(docker_log.read_text().splitlines(), [f"rm -f {shared}", f"network rm {shared}-anchor"])
                self.assertIn("END zero=0 " + ("modeling" if old_lane == "modeling" else "zero-peer") + "=0", (job / "status.log").read_text())
            finally:
                release.touch()
                for process in (old, new):
                    if process is not None and process.poll() is None:
                        process.kill()
                        process.wait(5)


if __name__ == "__main__":
    unittest.main()
