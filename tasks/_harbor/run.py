"""Build the allowlisted local evaluator and run the selected Harbor task."""
import argparse
import json
import uuid
import os
from pathlib import Path
import shutil
import hashlib
import subprocess
import tarfile
from resources import run_observed

ROOT = Path(__file__).resolve().parents[2]
p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--entry", type=Path, required=True, help="benchmark model + harness config.json")
p.add_argument("--shared", type=Path, help="local read-only shared release")
p.add_argument("--examples", type=Path, help="local read-only examples release")
p.add_argument("--case", type=int, default=1, help="one-based ZeroShot paper/seed-42 item")
p.add_argument("--roster", type=Path, help="private directory containing only the approved V2 roster.json")
p.add_argument("--roster-sha256", default="")
p.add_argument("--jobs-dir", type=Path, default=ROOT/"processing/harbor-jobs")
a = p.parse_args()
entry = a.entry.resolve(strict=True)
profile = json.loads(entry.read_text())
a.task = profile["task"]
if a.task not in ("copy_trading_zeroshot", "copy_trading_modeling") or entry.parent.parent != ROOT/"benchmarks"/a.task:
    p.error("entry must belong to the selected task in benchmarks/")
if profile["orchestrator"] != "harbor":
    p.error("not a Harbor entry")
a.agent, a.model, effort = profile["harness"], profile["model"], profile["reasoning_effort"]
smoke = a.agent == "oracle"
if smoke and any((a.shared,a.examples,a.roster,a.model)):
    p.error("oracle runs only invented fixtures; do not supply a release or model")
if not smoke and (not a.model or not a.shared or not a.examples):
    p.error("model runs require an explicit model and both existing release paths")
if not smoke and a.task == "copy_trading_modeling" and (not a.roster or len(a.roster_sha256) != 64):
    p.error("V2 needs its owner-approved roster and independently pinned digest")
if not 1 <= a.case <= 200:
    p.error("ZeroShot case must be 1..200")
fixtures = ROOT / "tasks/_harbor/fixture"
paths = [((a.shared or fixtures/"shared").resolve(strict=True)),
         ((a.examples or fixtures/"examples").resolve(strict=True)),
         ((a.roster or fixtures/"examples").resolve(strict=True))]
if not all(x.is_dir() for x in paths):
    p.error("expected dataset directories")
if a.roster and set(x.name for x in paths[2].iterdir()) != {"roster.json"}:
    p.error("use a directory containing only roster.json")
harbor = shutil.which("harbor")
if not harbor or subprocess.check_output([harbor, "--version"],text=True).strip() != "0.15.0":
    p.error("install Kaggle starter's Harbor CLI first: uv tool install harbor==0.15.0")
# Only tracked task code and the existing public synthetic fixture enter the image;
# neither the checkout (which may contain credentials) nor datasets are a build context.
inputs = subprocess.check_output(["git","ls-files","-z","--",
        "tasks/copy_trading_zeroshot","tasks/copy_trading_modeling","tasks/input_releases.py","kaggle-kit/mount.py",
        "kaggle-kit/compatibility/synthetic_cases.py","tasks/_harbor/serve.py",
        "tasks/_harbor/Dockerfile","LICENSE"],cwd=ROOT).decode().split("\0")
inputs = [s for s in inputs if s and "/harbor/" not in s and
          (s.endswith((".py",".json","requirements-mcp.txt","Dockerfile")) or s=="LICENSE")]
# Fingerprint the MCP build inputs to make the stable image tag reproducible.
h = hashlib.sha256()
for s in sorted(inputs):
    h.update(s.encode()+b"\0"+hashlib.sha256((ROOT/s).read_bytes()).digest())
# Stable business image tags; a source fingerprint allows reuse across trials
# and rebuilds only after the corresponding inputs change.
LABEL = "org.memebench.source-sha256"

def meta(image, field):
    return subprocess.run(["docker", "image", "inspect", "--format", field, image],
                          capture_output=True, text=True).stdout.strip()

def ensure_image(image, digest, build):
    if meta(image, '{{index .Config.Labels "' + LABEL + '"}}') == digest:
        return
    old_id = meta(image, "{{.Id}}")
    build(["docker", "build", "--label", f"{LABEL}={digest}", "-t", image])
    # Rebuilding a canonical tag does not keep an obsolete untagged image.
    if old_id and old_id != meta(image, "{{.Id}}") and meta(old_id, "{{json .RepoTags}}") in ("[]", "null"):
        subprocess.run(["docker", "image", "rm", old_id], check=False)

def build_mcp(args):
    with subprocess.Popen([*args, "-f", "tasks/_harbor/Dockerfile", "-"], stdin=subprocess.PIPE) as build:
        with tarfile.open(fileobj=build.stdin,mode="w|gz") as tar:
            for name in inputs:
                tar.add(ROOT/name,arcname=name,recursive=False)
        build.stdin.close()
        if build.wait(): raise SystemExit("building local MCP image failed")

def build_agent(args):
    subprocess.run([*args, "-"], input=agent_dockerfile.read_bytes(), check=True)

agent_dockerfile = ROOT/"tasks/_harbor/agent.Dockerfile"
ensure_image("memebench-mcp:local", h.hexdigest(), build_mcp)
ensure_image("memebench-agent:local", hashlib.sha256(agent_dockerfile.read_bytes()).hexdigest(), build_agent)
env = dict(os.environ, MEME_INPUT_MODE="synthetic" if smoke else "local-release",
           MEME_SHARED=str(paths[0]), MEME_EXAMPLES=str(paths[1]), MEME_ROSTER=str(paths[2]),
           MEME_ROSTER_SHA256=a.roster_sha256,MEME_CASE=str(a.case),
           MEME_UID=str(os.getuid()),MEME_GID=str(os.getgid()))
task_dir = ROOT/"tasks"/a.task/"harbor"
jobs = a.jobs_dir.resolve()
jobs.mkdir(parents=True,exist_ok=True)
job_name = a.task + "-" + uuid.uuid4().hex[:12]
cmd = [harbor,"run","-p",str(task_dir),"-a",a.agent,"-n","1","-r","0","--job-name",job_name,"-o",str(jobs)]
if a.model: cmd += ["-m", a.model]
if effort: cmd += ["--ak", "reasoning_effort="+effort]
run_observed(cmd, env, task_dir, jobs/job_name)
# Harbor can return exit zero even when a trial failed during verification.
trial, = (jobs/job_name).glob("*/result.json")
rec = json.loads(trial.read_text())
reward = (rec.get("verifier_result") or {}).get("rewards") or {}
expected = 1 if a.task=="copy_trading_zeroshot" else 200
if rec.get("exception_info") or reward.get("scored_cases") != expected:
    raise SystemExit(f"Harbor trial did not verify: {trial}")
print(f"{'Synthetic transport check' if smoke else 'Local replay'} verified: {trial}")
