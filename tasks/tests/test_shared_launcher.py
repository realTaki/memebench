"""Exercise actual shared queue/adoption shell logic with invented local entries.
No Docker daemon, data release, credentials or model calls.
"""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "_harbor/run_shared.sh"


class SharedLauncher(unittest.TestCase):
    def test_single_lane_then_adopt_peer(self):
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
                    f'printf "%s\\n" "{lane}" >> "$MOCK_LOG"\n'
                    + ('while [[ ! -e "$MOCK_RELEASE" ]]; do sleep .05; done\n'
                       if lane == "modeling" else "exit 0\n"))
                script.chmod(0o755)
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
                       MOCK_RELEASE=str(release))
            common = ["--jobs-dir", str(job), "--shared", str(root), "--examples", str(root)]
            self.assertNotEqual(subprocess.run([str(launch), *common], env=env,
                                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode, 0)
            # A fresh arbitrary image-source override is not a general
            # recovery mechanism: only the exact operator-reviewed solo job.
            self.assertNotEqual(subprocess.run([str(launch), *common, "--zero", str(entries["zero"]),
                                               "--shared-image-source", source], env=env,
                                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode, 0)
            old = subprocess.Popen([str(launch), *common, "--modeling", str(entries["modeling"])],
                                   env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            new = None
            try:
                end = time.monotonic() + 5
                while time.monotonic() < end:
                    if (job / "modeling.active.pid").is_file() and log.is_file():
                        break
                    time.sleep(.02)
                active = int((job / "modeling.active.pid").read_text())
                peer = int((job / "modeling.queue.pid").read_text())
                self.assertEqual(log.read_text().splitlines(), ["modeling"])
                self.assertFalse((job / "zero.active.pid").exists())
                shared = (job / "status.log").read_text().split("shared=", 1)[1].split()[0]
                # Retire only the idle owner; the actual existing peer and its
                # child continue exactly as in a production lane handoff.
                old.kill(); old.wait(5)
                new = subprocess.Popen([str(launch), *common, "--adopt-modeling-pid", str(peer),
                                        "--shared-name", shared, "--shared-image-source", source,
                                        "--zero", str(entries["zero"])], env=env,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                end = time.monotonic() + 5
                while time.monotonic() < end and log.read_text().splitlines() != ["modeling", "zero"]:
                    time.sleep(.02)
                self.assertEqual(log.read_text().splitlines(), ["modeling", "zero"])
                self.assertEqual(int((job / "modeling.active.pid").read_text()), active)
                self.assertFalse(docker_log.exists())
                release.touch()
                self.assertEqual(new.wait(12), 0)
                self.assertEqual(docker_log.read_text().splitlines(), [f"rm -f {shared}", f"network rm {shared}-anchor"])
                self.assertIn("END zero=0 modeling=0", (job / "status.log").read_text())
            finally:
                release.touch()
                for process in (old, new):
                    if process is not None and process.poll() is None:
                        process.kill()
                        process.wait(5)


if __name__ == "__main__":
    unittest.main()
