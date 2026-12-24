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
import tempfile
import shlex
import sys
from resources import run_observed
from zeroshot_job import prepare
from job_session import start_mcp

ROOT = Path(__file__).resolve().parents[2]
p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--entry", type=Path, required=True, help="benchmark model + harness config.json")
p.add_argument("--shared", type=Path, help="local read-only shared release")
p.add_argument("--examples", type=Path, help="local read-only examples release")
p.add_argument("--seed", type=int, default=42, help="ZeroShot sampling seed (default: 42)")
p.add_argument("--size", type=int, help="ZeroShot case count (default: 200; oracle: 3)")
p.add_argument("--case", type=int, help="optional single synthetic case for diagnosis")
p.add_argument("--resume",type=Path,help="Resume only missing independent cases from a verified original native job")
p.add_argument("--recover-provider-failed",action="store_true",help="Restart one unresolved, explicitly verified upstream failed terminal per ordinal; preserve original usage")
p.add_argument("--dry-run", action="store_true", help="validate the ZeroShot roster and native taskset, without a trial or model")
p.add_argument("--roster", type=Path, help="private directory containing only the approved V2 roster.json")
p.add_argument("--roster-sha256", default="")
p.add_argument("--jobs-dir", type=Path, default=ROOT/"processing/harbor-jobs")
a = p.parse_args()
entry = a.entry.resolve(strict=True)
profile = json.loads(entry.read_text())
a.task = profile.get("task","copy_trading_zeroshot")
if a.task not in ("copy_trading_zeroshot", "copy_trading_modeling"):
    p.error("unknown Harbor task")
if profile["harness"] == "oracle":
    if entry != ROOT/"tasks"/"_harbor"/"tests"/a.task/"config.json":
        p.error("scripted oracle entries belong to tasks/_harbor/tests/")
elif entry.parent.parent != ROOT/"benchmarks"/a.task:
    p.error("model entry must belong to the selected task in benchmarks/")
if profile.get("orchestrator","harbor") != "harbor":
    p.error("not a Harbor entry")
a.agent, a.model, effort = profile["harness"], profile["model"], profile["reasoning_effort"]
smoke = a.agent == "oracle"
if smoke and any((a.shared,a.examples,a.roster,a.model)):
    p.error("oracle runs only invented fixtures; do not supply a release or model")
if not smoke and (not a.model or not a.shared or not a.examples):
    p.error("model runs require an explicit model and both existing release paths")
if not smoke and a.task == "copy_trading_modeling" and (not a.roster or len(a.roster_sha256) != 64):
    p.error("V2 needs its owner-approved roster and independently pinned digest")
zero = a.task == "copy_trading_zeroshot"
size = (3 if smoke else 200) if a.size is None else a.size
if not zero and (a.size is not None or a.case is not None or a.dry_run or a.seed != 42):
    p.error("seed/size/case/dry-run belong to ZeroShot; Modeling retains its sealed roster")
if not 1 <= size <= 10000:
    p.error("size must be between 1 and 10000 and within the eligible pool")
if a.case is not None and (not smoke or not 1 <= a.case <= size):
    p.error("--case is a single synthetic diagnostic within --size")
real_luna = zero and not smoke and a.model == "gpt-6-luna" and a.agent in ("simple-agent","pi-agent-session","codex-sdk") and effort=="medium"
if a.recover_provider_failed and (not real_luna or a.dry_run):
    p.error("Bounded provider recovery belongs to actual Luna native ZeroShot runs")
if a.resume and (not real_luna or a.case is not None):
    p.error("Resume requires an existing exact Luna native ZeroShot job")
if a.resume and json.loads((a.resume.resolve(strict=True)/"batch-plan.json").read_text()).get("evaluation_protocol")!="local-query-artifact-native-v2":
    p.error("Old inline-page runs are diagnostic and cannot be mixed with the native local-query cohort")
if zero and not smoke and not a.dry_run and not real_luna:
    p.error("Only the three exact subscription Luna Medium harnesses have a fixed provider route")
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
# The same installed Harbor environment already provides pyarrow and the
# native task parser. Reuse it instead of creating a second Python environment.
def harbor_python():
    command = shlex.split(Path(harbor).open().readline().removeprefix("#!").strip())
    if not command or "python" not in command[-1]:
        raise SystemExit("Harbor's Python entry point is required for trusted roster checks")
    return command

jobs = a.jobs_dir.resolve()
jobs.mkdir(parents=True,exist_ok=True)
job_name = a.task + "-" + uuid.uuid4().hex[:12]
job = jobs/job_name
job.mkdir(mode=0o700)
task_dir = ROOT/"tasks"/a.task/"harbor"
env = dict(os.environ, MEME_INPUT_MODE="synthetic" if smoke else "local-release",
           MEME_SHARED=str(paths[0]), MEME_EXAMPLES=str(paths[1]), MEME_ROSTER=str(paths[2]),
           MEME_ROSTER_SHA256=a.roster_sha256,
           MEME_UID=str(os.getuid()), MEME_GID=str(os.getgid()), PYTHONPATH=str(ROOT),
           MEME_SEED=str(a.seed), MEME_SIZE=str(size), MEME_JOB_EVIDENCE=str(job/"private"/"mcp-evidence"))
if real_luna:
    auth_rel=".codex/auth.json" if a.agent=="codex-sdk" else ".pi/agent/auth.json"
    auth=Path.home()/auth_rel
    if not auth.is_file() or auth.stat().st_mode & 0o077:
        p.error("Existing private subscription login file required")
    env.update(MEME_AUTH_FILE=str(auth),MEME_PROVIDER_AUTH="codex-store" if a.agent=="codex-sdk" else "pi-store",
               MEME_QUERY_ARTIFACTS="1",MEME_QUERY_ROOT=str(job/"private"/"query-files"))
if zero and smoke:
    (job/"private").mkdir(mode=0o700)
if zero:
    ordinals = [a.case] if a.case is not None else list(range(1,size+1))
    evaluator = harbor_python()
    commit = subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
    if not smoke:
        private = job/"private"
        private.mkdir(mode=0o700)
        roster = private/"roster.json"
        prep=[*evaluator,"-m","tasks.copy_trading_zeroshot.harbor_batch","resume-plan" if a.resume else "preflight",
              "--commit",commit,"--seed",str(a.seed),"--size",str(size),
              "--shared",str(paths[0]),"--examples",str(paths[1]),"--output",str(roster)]
        if a.resume:
            prep+=["--previous",str(a.resume.resolve(strict=True)),"--entry",str(entry.relative_to(ROOT))]
        subprocess.run(prep,cwd=ROOT,check=True)
        if a.resume:
            ordinals=json.loads((private/"resume.json").read_text())["missing"]
            if not ordinals:raise SystemExit("Original cohort already has all verified decisions")
        env.update(MEME_ROSTER=str(private),MEME_ROSTER_SHA256=hashlib.sha256(roster.read_bytes()).hexdigest())

# Only tracked task code and the existing public synthetic fixture enter the image;
# neither the checkout (which may contain credentials) nor datasets are a build context.
inputs = subprocess.check_output(["git","ls-files","-z","--",
        "tasks/copy_trading_zeroshot","tasks/copy_trading_modeling","tasks/input_releases.py","kaggle-kit/mount.py",
        "kaggle-kit/compatibility/synthetic_cases.py","tasks/_harbor/serve.py",
        "tasks/_harbor/Dockerfile","LICENSE"],cwd=ROOT).decode().split("\0")
inputs += ["tasks/_harbor/provider.py"]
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

# The participant gets only tracked public executable source; no responses,
# historical results, datasets, local keys, node_modules, or host directories.
agent_inputs = subprocess.check_output(["git","ls-files","-z","--",
    "tasks/copy_trading_zeroshot","tasks/_harbor/participant.py","tasks/_harbor/outcome.py","tasks/input_releases.py",
    "benchmarks/copy_trading_zeroshot/simple-agent+GPT-6-Luna-Medium",
    "benchmarks/copy_trading_zeroshot/codex-sdk+GPT-6-Luna-Medium",
    "benchmarks/copy_trading_zeroshot/pi-agent-session+GPT-6-Luna-Medium","package.json","package-lock.json"],cwd=ROOT).decode().split("\0")
agent_inputs = [f for f in agent_inputs if f and "/harbor/" not in f and
    not any(x in f for x in ("/v8-","/v9-","/fixture/","/reports/")) and f.endswith((".py",".json",".mjs",".sh",".Dockerfile"))]
# Host-only Harbor orchestration edits do not rebuild participant layers.
agent_inputs += ["tasks/_harbor/participant.py"]
agent_hash=hashlib.sha256()
for name in sorted(set(agent_inputs)):
    agent_hash.update(name.encode()+b"\0"+hashlib.sha256((ROOT/name).read_bytes()).digest())
agent_hash.update((ROOT/"tasks/_harbor/agent.Dockerfile").read_bytes())
agent_target={"codex-sdk":"luna-codex","pi-agent-session":"luna-pi","simple-agent":"luna-simple"}.get(a.agent,"oracle") if real_luna else "oracle"
agent_image={"luna-codex":"memebench-agent:codex","luna-pi":"memebench-agent:pi","luna-simple":"memebench-agent:simple"}.get(agent_target,"memebench-agent:local")
agent_hash.update(str(os.getuid()).encode()+b":"+str(os.getgid()).encode()+b":"+agent_target.encode())
def build_agent(args):
    with subprocess.Popen([*args,"-f","tasks/_harbor/agent.Dockerfile","--target",agent_target,"--build-arg",f"AGENT_UID={os.getuid()}","--build-arg",f"AGENT_GID={os.getgid()}","-"],stdin=subprocess.PIPE) as build:
        with tarfile.open(fileobj=build.stdin,mode="w|gz") as tar:
            for name in sorted(set(agent_inputs + ["tasks/_harbor/agent.Dockerfile"])):
                tar.add(ROOT/name,arcname=name,recursive=False)
        build.stdin.close()
        if build.wait(): raise SystemExit("building local Agent image failed")

agent_dockerfile = ROOT/"tasks/_harbor/agent.Dockerfile"
if not a.dry_run:
    ensure_image("memebench-mcp:local", h.hexdigest(), build_mcp)
    ensure_image(agent_image, agent_hash.hexdigest(), build_agent)

def harbor_cmd(path):
    cmd = [harbor,"run","-p",str(path),"-a",a.agent,"-n","1","-r","0","--job-name",job_name,"-o",str(jobs)]
    if a.model: cmd += ["-m", a.model]
    if effort: cmd += ["--ak", "reasoning_effort="+effort]
    return cmd

if zero:
    retry_job=None
    with tempfile.TemporaryDirectory(prefix="native-taskset-",dir=jobs) as directory:
        dataset = Path(directory)/"tasks"
        plan = prepare(task_dir,dataset,ordinals,seed=a.seed,size=size,synthetic=smoke,persistent=True,provider=real_luna, agent_image=agent_image, agent_auth=False,query_files=real_luna)
        plan["commit"] = commit
        if real_luna:plan["evaluation_protocol"]="local-query-artifact-native-v2"
        if not smoke:
            data = json.loads(roster.read_text())
            plan.update(queue_sha256=data["queue_sha256"],roster_sha256=env["MEME_ROSTER_SHA256"],
                        official_cohort=data["release"] is not None)
        (job/"batch-plan.json").write_text(json.dumps(plan,indent=2)+"\n")
        native = {"job_name":job_name,"jobs_dir":str(jobs),"n_attempts":1,"n_concurrent_trials":1,
                  "retry":{"max_retries":0},
                  "agents":[{"name":a.agent,"model_name":a.model,
                             "kwargs":{"reasoning_effort":effort} if effort else {}}],
                  "tasks":[{"path":str(dataset/c["task"])} for c in plan["cases"]]}
        native["environment"]={"import_path":"tasks._harbor.persistent:PersistentMCP"}
        if real_luna:
            native["agents"]=[{"import_path":"tasks._harbor.harbor_agent:LunaHarness","model_name":a.model,"kwargs":{"harness":a.agent}}]
        native_path = job/"native-job-input.json"
        native_path.write_text(json.dumps(native,indent=2)+"\n")
        subprocess.run([*evaluator,"-c",
                        "import sys;from pathlib import Path;from harbor.models.job.config import JobConfig; "
                        "from harbor.models.task.task import Task; "
                        "cfg=JobConfig.model_validate_json(Path(sys.argv[1]).read_text()); "
                        "tasks=[Task(c.path) for c in cfg.tasks]; "
                        "assert len(tasks)==int(sys.argv[2]) and cfg.n_concurrent_trials==1; "
                        "print('Native task descriptors:',len(tasks))",
                        str(native_path),str(len(ordinals))],check=True,cwd=ROOT)
        if a.dry_run:
            print("Dry run verified: "+str(job/"batch-plan.json"))
        else:
            try:
                with start_mcp(env,job_name,real=real_luna):
                    run_observed([harbor,"run","-c",str(native_path)],env,task_dir,job,expected_trials=len(ordinals))
            except SystemExit:
                # Sidecar context has already exited. Only a positively
                # reviewed provider failure can initiate another native job.
                if not a.recover_provider_failed or not (job/"stopped.json").is_file():raise
                subprocess.run([*evaluator,"-m","tasks._harbor.provider_recovery",str(job)],check=True,cwd=ROOT)
                retry_job=job
            if retry_job is None:
                reconcile=[*evaluator,"-m","tasks.copy_trading_zeroshot.harbor_batch","reconcile",
                           "--job",str(job),"--ordinals",",".join(map(str,range(1,size+1) if a.resume else ordinals)),
                       "--shared",str(paths[0]),"--examples",str(paths[1]),
                       "--seed",str(a.seed),"--size",str(size)]
                if smoke:
                    reconcile+=["--synthetic"]
                else:
                    observed=set()
                    for meter in job.glob("*__*/artifacts/evidence/provider.jsonl"):
                        for line in meter.read_text().splitlines():
                            row=json.loads(line)
                            if row.get("event") in ("response.completed","response.done","response.incomplete"):
                                observed.add(row.get("model"))
                    if not observed or any(not isinstance(m,str) or not (m=="gpt-6-luna" or m.startswith("gpt-6-luna-20")) for m in observed):
                        raise SystemExit("Provider-returned exact Luna identity absent or mismatched")
                    if len(observed)!=1:raise SystemExit("Mixed provider model revisions")
                    metadata={"configuration":str(entry.relative_to(ROOT)),"system":{
                        "provider":"openai-codex","requested_model":a.model,"returned_model":next(iter(observed)),
                        "server_revision":None,"harness":a.agent,"harness_version":
                        "0.174.0" if a.agent=="codex-sdk" else "1.8.0",
                        "reasoning_effort":effort,"auth_mode":"subscription_oauth","evaluation_protocol":"local-query-artifact-native-v2"}}
                    metadata_path=job/"system.json"
                    metadata_path.write_text(json.dumps(metadata))
                    reconcile+=["--entry",str(metadata_path)]
                subprocess.run(reconcile,check=True,cwd=ROOT)
    if retry_job is not None:
        # Exact same CLI configuration, source, resource profile and roster.
        # Native run.py validates the hash-bound parent and dispatches missing
        # ordinals; exec preserves the coordinator's worker PID.
        if subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()!=commit:
            raise SystemExit("Checkout changed before bounded recovery")
        os.execv(sys.executable,[sys.executable,str(Path(__file__).resolve()),"--entry",str(entry),
                 "--shared",str(paths[0]),"--examples",str(paths[1]),"--seed",str(a.seed),
                 "--size",str(size),"--jobs-dir",str(jobs),"--resume",str(retry_job),
                 "--recover-provider-failed"])
else:
    run_observed(harbor_cmd(task_dir),env,task_dir,job)
    trial, = job.glob("*/result.json")
    rec = json.loads(trial.read_text())
    reward = (rec.get("verifier_result") or {}).get("rewards") or {}
    if rec.get("exception_info") or reward.get("scored_cases") != 200:
        raise SystemExit(f"Harbor trial did not verify: {trial}")
    print(f"{'Synthetic transport check' if smoke else 'Local replay'} verified: {trial}")
