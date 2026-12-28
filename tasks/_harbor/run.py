"""Build the allowlisted local evaluator and run the selected Harbor task."""
import argparse
import atexit
import contextlib
import fcntl
import json
import uuid
import os
from pathlib import Path
import shutil
import hashlib
import subprocess
import tempfile
import shlex
import sys
from resources import run_observed
from zeroshot_job import prepare
from job_session import start_mcp
from image_inputs import (participant_sources, native_agent_image_ref,
                          ensure_source_agent_image, verify_source_agent_resources)
from network import validate_provider_hosts,provider_routes,compose_egress
from native_profile import native_supported,profile_path,MODELS,HARNESSES,TASKS,validate_native_auth

DIRECT_PROTOCOL="local-query-artifact-native-direct-pnl-v5"
TASK_PROMPT_VERSION="paper-aligned-copy-pnl-v5-zeroshot-initial-metadata"

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from tasks.copy_trading_zeroshot.mcp.evidence_projection import ARMS as PROJECTIONS,projection_sha256,SIGNAL_IDENTITY_POLICY,SIGNAL_METADATA_SUPPLEMENT
p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--entry", type=Path, required=True, help="model/harness or scripted test config.json")
p.add_argument("--shared", type=Path, help="local read-only shared release")
p.add_argument("--examples", type=Path, help="local read-only examples release")
p.add_argument("--examples-version", type=int, choices=(1,2), help="require this exact numbered task release")
p.add_argument("--seed", type=int, default=42, help="sampling seed (default: 42)")
p.add_argument("--size", type=int, help="case count (ZeroShot 200, Modeling 500; ZeroShot oracle 3)")
p.add_argument("--paper-sample",action=argparse.BooleanOptionalAction,default=True,help="sample the paper subset (default); --no-paper-sample uses all eligible signals")
p.add_argument("--case", type=int, help="optional single synthetic case for diagnosis")
p.add_argument("--evidence-projection",choices=PROJECTIONS,help="Task-specific Q1 evidence treatment (fresh default: full; resume retains sealed prior)")
p.add_argument("--resume",type=Path,help="Resume only missing independent cases from a verified original native job")
p.add_argument("--recover-provider-failed",action="store_true",help="Restart one unresolved, explicitly verified upstream failed terminal per ordinal; preserve original usage")
p.add_argument("--dry-run", action="store_true", help="validate the selected seeded roster and native taskset without a trial or model")
p.add_argument("--qualify-server-roster", action="store_true",
               help="with --dry-run, verify real MCP server admission without starting a participant/model")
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
if smoke and any((a.shared,a.examples,a.model)):
    p.error("oracle runs only invented fixtures; do not supply a release or model")
if not smoke and (not a.model or not a.shared or not a.examples):
    p.error("model runs require an explicit model and both existing release paths")
zero = a.task == "copy_trading_zeroshot"
size = (3 if zero and smoke else 500 if not zero and not smoke else 200) if a.size is None else a.size
if not zero and (a.case is not None or a.resume or a.recover_provider_failed):
    p.error("Modeling is one shared native session; independent ZeroShot case recovery does not apply")
if size < 1 or (zero and size > 10000):
    p.error("size must be positive and within the eligible pool (ZeroShot maximum 10000)")
if a.case is not None and (not smoke or not 1 <= a.case <= size):
    p.error("--case is a single synthetic diagnostic within --size")
real_native = not smoke and native_supported(a.agent,a.model,effort)
if real_native and entry != ROOT/profile_path(a.task,a.agent,a.model):
    p.error("Expected the exact model/Harness profile")
if a.recover_provider_failed and (not real_native or a.dry_run):
    p.error("Bounded provider recovery belongs to actual native ZeroShot runs")
if a.resume and (not real_native or a.case is not None):
    p.error("Resume requires an existing exact native ZeroShot job")
prior=json.loads((a.resume.resolve(strict=True)/"batch-plan.json").read_text()) if a.resume else None
from tasks._harbor.provider_block import POLICY as PROVIDER_BLOCK_POLICY
if prior is not None and prior.get("provider_block_policy")!=PROVIDER_BLOCK_POLICY:
    p.error("Cannot resume across the prospective provider-block outcome policy; use the original pinned source")
from tasks._harbor.provider_recovery import selected_resume_projection
try:
    a.evidence_projection=selected_resume_projection(a.evidence_projection,prior,PROJECTIONS)
except ValueError as exc:
    p.error(str(exc))
projection={"evidence_projection":a.evidence_projection,"evidence_projection_sha256":projection_sha256() if zero else
            hashlib.sha256((ROOT/"tasks/copy_trading_modeling/evidence_projection.py").read_bytes()).hexdigest()}
historical_recovery=False
transport_recovery=None
codex_completion_recovery=None
# The reviewed parent-completion race is a participant-only change. Keeping
# the exact old/new blobs here prevents this receipt from authorizing another
# adapter change. The continuation must be an immutable descendant containing
# only the reviewed source and regression paths, identical to canonical main.
# Its explicit participant archive source also pins the original dependency
# versions in the Codex-only Docker stage; this is not an evaluator migration.
CODEX_DRAIN_PATH="benchmarks/copy_trading_zeroshot/codex-sdk+GPT-6-Luna-Medium/agent/orchestrate.mjs"
CODEX_DRAIN_OLD_SHA="f423ca190474317ec295b8970091f30f76a494877dcdc808b509961ce71d4630"
CODEX_DRAIN_NEW_SHA="aeaaf56d5ef6bb0addc4551f11ab9bdcb680703f1bc3b024ac5dad774b4de1b3"
CODEX_DOCKERFILE_PATH="tasks/_harbor/agent.Dockerfile"
CODEX_DOCKERFILE_OLD_SHA="5f132c40a16db711b21fc60463654370ef939dacd78d4ddd282954b5ed782a79"
CODEX_DOCKERFILE_PIN_SHA="9ba6a30ee0af10f41197d250c408bda3a489f5e6951a971707980b6822aa7be5"
CODEX_DRAIN_REPAIR_PATHS={CODEX_DRAIN_PATH,"tasks/tests/test_native_tool_trace.mjs",
    "tasks/_harbor/provider_recovery.py","tasks/tests/test_harbor_provider_recovery.py",
    "tasks/_harbor/run.py"}
if a.resume:
    from tasks._harbor.rate_limit_recovery import (REASON, ORIGINAL_SOURCE, CLEAN_MCP_SOURCE,
                                                  exact_original, source_equivalence, ORIGINAL_ENTRY)
    review_path=a.resume.resolve(strict=True)/"private/provider-infrastructure-review.json"
    historical_recovery=review_path.is_file() and json.loads(review_path.read_text()).get("reason")==REASON
    if historical_recovery:
        exact_original(a.resume)
        current_source=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
        if not source_equivalence(ORIGINAL_SOURCE,current_source,str(entry.relative_to(ROOT))):
            p.error("Exact historical Luna recovery source proof missing")
        if a.recover_provider_failed:
            p.error("Reviewed rate-limit recovery is once-only")
    if prior.get("evaluation_protocol")!=DIRECT_PROTOCOL or prior.get("task_instruction_version")!=TASK_PROMPT_VERSION:
        p.error("Prior treatment, provider route or task instruction is a separate cohort")
    if any(prior.get(key)!=value for key,value in projection.items()):
        p.error("Cannot resume with a different evidence projection")

if not smoke and not real_native:
    p.error("Expected a supported native subscription model/Harness profile")
if a.qualify_server_roster and (not a.dry_run or smoke):
    p.error("Server roster qualification requires a real-data dry run")
server_owned=not smoke and not a.resume and (not a.dry_run or a.qualify_server_roster)
fixtures = ROOT / "tasks/_harbor/fixture"
paths = [((a.shared or fixtures/"shared").resolve(strict=True)),
         ((a.examples or fixtures/"examples").resolve(strict=True)),
         (fixtures/"examples").resolve(strict=True)]
if not all(x.is_dir() for x in paths):
    p.error("expected dataset directories")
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

# The documented run.sh defaults to system Python, while the existing Harbor
# environment owns PyArrow. The actual MCP independently verifies the pinned
# file size/footer/full V2 digest before it admits any fresh roster.
examples_release,examples_v2_sha=1,None
if not smoke:
    examples_release,examples_v2_sha=json.loads(subprocess.check_output(
        [*harbor_python(),"-c","import json,sys;from tasks.copy_trading_zeroshot.release import examples_version,EXAMPLES_V2_SHA256;print(json.dumps([examples_version(sys.argv[1]),EXAMPLES_V2_SHA256]))",str(paths[1])],
        cwd=ROOT,text=True))
if a.examples_version is not None and (smoke or a.examples_version!=examples_release):
    p.error("Expected the explicitly selected numbered examples release")

jobs = a.jobs_dir.resolve()
jobs.mkdir(parents=True,exist_ok=True)
job_name = a.task + "-" + uuid.uuid4().hex[:12]
job = jobs/job_name
job.mkdir(mode=0o700)
task_dir = ROOT/"tasks"/a.task/"harbor"
env = dict(os.environ, MEME_INPUT_MODE="synthetic" if smoke else "local-release",
           MEME_SHARED=str(paths[0]), MEME_EXAMPLES=str(paths[1]), MEME_ROSTER=str(paths[2]),
           MEME_ROSTER_SHA256="",
           MEME_UID=str(os.getuid()), MEME_GID=str(os.getgid()), PYTHONPATH=str(ROOT),
           MEME_SEED=str(a.seed), MEME_SIZE=str(size), MEME_PAPER_SAMPLE="1" if a.paper_sample else "0", MEME_JOB_EVIDENCE=str(job/"private"/"mcp-evidence"))
env.update(MEME_EVIDENCE_PROJECTION=projection["evidence_projection"],
           MEME_EVIDENCE_PROJECTION_SHA256=projection["evidence_projection_sha256"])
if real_native:
    env["MEME_REQUESTED_MODEL"]=a.model
    selected_auth=validate_native_auth(profile)
    hosts=validate_provider_hosts(profile["provider_hosts"])
    auth_rel=profile["runtime_auth_file"]
    if Path(auth_rel).is_absolute() or ".." in Path(auth_rel).parts:
        p.error("runtime_auth_file must be relative to the owner home")
if real_native and not a.dry_run:
    if a.model=="step-5":
        import outcome
        if selected_auth not in getattr(outcome,"SUPPORTED_RECEIPT_AUTH_MODES",()):
            p.error("Step-5 API-key receipt qualification is pending the next shared evaluator rebuild")
    auth=Path.home()/auth_rel
    if not auth.is_file() or auth.stat().st_mode & 0o077:
        p.error("Existing private native authentication file required")
    routes=provider_routes(hosts)
    env.update(MEME_PROVIDER_ROUTES=json.dumps(routes),MEME_AUTH_FILE=str(auth),
               MEME_QUERY_ARTIFACTS="1",MEME_QUERY_ROOT=str(job/"private"/"query-files"),
               MEME_AGENT_TELEMETRY=str(job/"private"/"agent-telemetry"))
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
        if not a.paper_sample:prep+=["--no-paper-sample"]
        if a.resume:
            prep+=["--previous",str(a.resume.resolve(strict=True)),"--entry",str(entry.relative_to(ROOT))]
        if not server_owned:
            subprocess.run(prep,cwd=ROOT,check=True)
        if a.resume:
            resume_plan=json.loads((private/"resume.json").read_text())
            ordinals=resume_plan["missing"]
            if a.agent=="codex-sdk":
                previous=a.resume.resolve(strict=True)
                review_path=previous/"private/codex-parent-completion-review.json"
                def source_blob(revision,path):
                    return subprocess.check_output(["git","show",f"{revision}:{path}"],cwd=ROOT)
                original_source=prior["commit"]
                before=hashlib.sha256(source_blob(original_source,CODEX_DRAIN_PATH)).hexdigest()
                after=hashlib.sha256(source_blob(commit,CODEX_DRAIN_PATH)).hexdigest()
                drain_transition=(before==CODEX_DRAIN_OLD_SHA and after==CODEX_DRAIN_NEW_SHA)
                if drain_transition or review_path.is_file():
                    if not (drain_transition and review_path.is_file() and not historical_recovery
                            and not a.recover_provider_failed):
                        raise SystemExit("Explicit reviewed Codex parent-completion recovery required")
                    review=json.loads(subprocess.check_output([*evaluator,"-c",
                        "import json,sys;from tasks._harbor.provider_recovery import verified_codex_parent_completion;"
                        "print(json.dumps(verified_codex_parent_completion(sys.argv[1])))",str(previous)],cwd=ROOT,text=True))
                    changed=set(subprocess.check_output(["git","diff","--name-only",original_source,commit],
                        cwd=ROOT,text=True).splitlines())
                    canonical=subprocess.check_output(["git","rev-parse","origin/main"],cwd=ROOT,text=True).strip()
                    lineage_digest=hashlib.sha256(json.dumps(resume_plan["execution_lineage"],
                        sort_keys=True,separators=(",",":")).encode()).hexdigest()
                    from resources import verified
                    original_resources=json.loads((previous/review["trial"]/"resources.json").read_text())
                    original_mcp=prior["mcp_source_commit"]
                    entry_name=str(entry.relative_to(ROOT))
                    if not (changed==CODEX_DRAIN_REPAIR_PATHS
                            and all(source_blob(commit,path)==source_blob(canonical,path) for path in changed)
                            and review["original_source"]==original_source
                            and review["original_mcp_source"]==original_mcp
                            and review["configuration"]==prior["configuration"]==entry_name
                            and source_blob(original_source,entry_name)==entry.read_bytes()
                            and prior["requested_model"]==a.model and prior["reasoning_effort"]==effort
                            and prior["roster_origin"]=="mcp-server"
                            and review["roster_sha256"]==hashlib.sha256(roster.read_bytes()).hexdigest()
                            and review["server_roster_admission_sha256"]==prior["server_roster_admission_sha256"]
                            and hashlib.sha256((private/"mcp-evidence/roster-admission.json").read_bytes()).hexdigest()==review["server_roster_admission_sha256"]
                            and review["retained_lineage_sha256"]==lineage_digest
                            and review["retained_cases"]==len(resume_plan["retained"])
                            and resume_plan["retained"]==list(range(1,review["item"]))
                            and ordinals==list(range(review["item"],size+1))
                            and not resume_plan["invalidated_infrastructure_attempts"]
                            and env.get("MEME_SHARED_MCP_NAME")
                            and env.get("MEME_SHARED_MCP_SOURCE")==original_mcp
                            and verified(original_resources)
                            and all(x.get("kernel_cgroup") is not None for x in original_resources.values())
                            and hashlib.sha256(review_path.read_bytes()).hexdigest()==review["review_sha256"]):
                        raise SystemExit("Reviewed Codex repair source/profile/lineage differs")
                    marker=previous/"private/codex-parent-completion-recovery-dispatched.json"
                    if marker.exists():
                        raise SystemExit("Reviewed Codex parent-completion recovery already dispatched")
                    codex_completion_recovery={"review":review,"original_source":original_source,
                        "canonical_repair_source":canonical,"mcp_source":original_mcp,
                        "resources":original_resources,"marker":marker,"job":previous.name}
            if historical_recovery and (resume_plan["retained"]!=list(range(1,153)) or ordinals!=list(range(153,201))):
                raise SystemExit("Reviewed historical cohort no longer has exactly 152 retained and 48 missing")
            if not ordinals:raise SystemExit("Original cohort already has all verified decisions")
            # A reviewed, unsealed tool-transport attempt is a host recovery,
            # not a new participant treatment. Bind the exact original image
            # and evaluator from the verified trial, and allow only its
            # remaining independent cases in the original shared topology.
            from tasks._harbor.provider_recovery import (REVIEWED_TOOL_TRANSPORT_REASON,
                reviewed_transport_source_transition, reviewed_same_source_transport)
            reviews=[r for r in resume_plan["invalidated_infrastructure_attempts"]
                     if r["reason"]==REVIEWED_TOOL_TRANSPORT_REASON]
            if reviews:
                previous=a.resume.resolve(strict=True)
                continued=None
                if len(reviews)==2:
                    from tasks._harbor.provider_recovery import verified_continued_transport, verify_continued_transport_lineage
                    review,predecessor=verified_continued_transport(previous)
                    lineage_sha=verify_continued_transport_lineage(previous,resume_plan,review,predecessor)
                    continued={"predecessor":predecessor,"retained_lineage_sha256":lineage_sha}
                elif len(reviews)==1:
                    review=reviews[0]
                    from tasks._harbor.provider_recovery import READONLY_PAGE_REPLAY
                    if (previous/"private"/READONLY_PAGE_REPLAY).is_file():
                        from tasks._harbor.provider_recovery import verify_replayed_transport_lineage
                        checked,page_replay=json.loads(subprocess.check_output([*evaluator,"-c",
                            "import json,sys;from tasks._harbor.provider_recovery import verified_replayed_transport;"
                            "print(json.dumps(verified_replayed_transport(sys.argv[1])))",str(previous)],cwd=ROOT,text=True))
                        if review!=checked:raise SystemExit("Read-only page replay review changed")
                        lineage_sha=verify_replayed_transport_lineage(previous,resume_plan,review)
                        continued={"verified_readonly_page_replay":page_replay,"retained_lineage_sha256":lineage_sha}
                else:
                    raise SystemExit("Expected one reviewed fault or one distinct reviewed continuation")
                if historical_recovery or a.recover_provider_failed:
                    raise SystemExit("Expected explicit tool-transport recovery only")
                trial=previous/review["trial"]
                from resources import verified
                original_resources=json.loads((trial/"resources.json").read_text())
                original_source=prior["commit"]
                original_mcp=prior.get("mcp_source_commit")
                entry_name=str(entry.relative_to(ROOT))
                original_profile=subprocess.check_output(["git","show",f"{original_source}:{entry_name}"],cwd=ROOT)
                review_path=previous/"private/reviewed-infrastructure.json"
                source_addressed_recovery=bool(prior.get("agent_image_ref"))
                if source_addressed_recovery:
                    canonical=subprocess.check_output(["git","rev-parse","origin/main"],cwd=ROOT,text=True).strip()
                    source_ok=((continued is not None or prior.get("agent_source_commit")==original_source)
                        and prior.get("roster_origin")=="mcp-server"
                        and hashlib.sha256((private/"mcp-evidence/roster-admission.json").read_bytes()).hexdigest()==prior["server_roster_admission_sha256"]
                        and reviewed_same_source_transport(ROOT,original_source,commit,original_mcp,canonical,continued=continued is not None))
                else:
                    source_ok=(reviewed_transport_source_transition(ROOT,original_source,commit)
                        and reviewed_transport_source_transition(ROOT,original_mcp,commit))
                if not (review["job"]==previous.name and prior["configuration"]==entry_name
                        and a.agent=="simple-agent" and prior["requested_model"]==a.model
                        and prior["reasoning_effort"]==effort and original_profile==entry.read_bytes()
                        and source_ok
                        and env.get("MEME_SHARED_MCP_NAME")
                        and env.get("MEME_SHARED_MCP_SOURCE")==original_mcp
                        and verified(original_resources)
                        and all(x.get("kernel_cgroup") is not None for x in original_resources.values())
                        and resume_plan["retained"]==list(range(1,review["item"]))
                        and ordinals==list(range(review["item"],size+1))
                        and hashlib.sha256(review_path.read_bytes()).hexdigest()==review["review_sha256"]):
                    raise SystemExit("Reviewed tool-transport recovery source/profile/trials differ")
                marker=previous/"private/tool-transport-recovery-dispatched.json"
                if marker.exists():
                    raise SystemExit("Reviewed tool-transport recovery already dispatched")
                transport_recovery={"review":review,"original_source":prior["agent_source_commit"] if continued else original_source,
                    "mcp_source":original_mcp,"resources":original_resources,"marker":marker,
                    "source_addressed":source_addressed_recovery,"continued":continued}
            if a.qualify_server_roster and not (transport_recovery and transport_recovery["continued"]):
                raise SystemExit("Only a separately reviewed continuation may qualify a resumed server roster")
        env.update(MEME_ROSTER=str(private))
        if not server_owned:env["MEME_ROSTER_SHA256"]=hashlib.sha256(roster.read_bytes()).hexdigest()
        if a.resume and (private/"mcp-evidence/roster-admission.json").is_file():
            # Dry-run only verifies the already sealed proof; actual resume
            # starts the server with that immutable original admission.
            server_owned=not a.dry_run or a.qualify_server_roster
            env["MEME_ROSTER_COMMIT"]=json.loads(roster.read_text())["commit"]

if not zero:
    evaluator = harbor_python()
    commit = subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
    private = job/"private"; private.mkdir(mode=0o700)
    roster_dir = private/"roster"; roster_dir.mkdir(mode=0o700)
    query_root = private/"query-files"; query_root.mkdir(mode=0o700)
    evidence = private/"mcp-evidence"; evidence.mkdir(mode=0o700)
    agent_work = private/"agent-work"; agent_work.mkdir(mode=0o700)
    env.update(MEME_ROSTER=str(roster_dir),MEME_QUERY_ROOT=str(query_root),MEME_JOB_EVIDENCE=str(evidence),MEME_AGENT_WORK=str(agent_work))
    if smoke:
        # Synthetic fixture input must be outside processing/, as required by
        # the same history reader used by the real release. This disposable
        # fixture lives only for the native check.
        temp_root=Path("/workspace/tmp") if Path("/workspace/tmp").is_dir() else Path(tempfile.gettempdir())
        fixture_tmp=tempfile.TemporaryDirectory(prefix="dot-memebench-modeling-fixture-",dir=temp_root)
        fixture_dir=Path(fixture_tmp.name).resolve()
        # The actual history reader sees tiny invented Parquets, not a mocked
        # tool or production dataset. Use the identical seeded synthetic cutoff.
        subprocess.run([*evaluator,"-c", "from datetime import datetime,timedelta,timezone;from pathlib import Path;import sys;"
            "from tasks.copy_trading_modeling.seeded_roster import seeded_cutoff,ticks,stamp;from tasks.tests.test_modeling_history import create_fixture;"
            "s=datetime(2024,7,1,tzinfo=timezone.utc);e=s+timedelta(days=14);"
            "create_fixture(Path(sys.argv[1]),stamp(seeded_cutoff(ticks(s),ticks(e),int(sys.argv[2]))[0]))",str(fixture_dir),str(a.seed)],cwd=ROOT,check=True)
        if env.get("MEME_SHARED_MCP_NAME"):
            # Keep fixture generation outside processing/ (source reader
            # enforces that), then move only the tiny invented test files
            # into the shared container's read-only jobs mount.
            mounted_fixture=tempfile.TemporaryDirectory(prefix="modeling-synthetic-",dir=env["MEME_SHARED_MCP_JOB_ROOT"])
            for child in fixture_dir.iterdir():shutil.move(str(child),mounted_fixture.name)
            fixture_dir=Path(mounted_fixture.name)
            if env.get("MEME_SHARED_MCP_COMMON_EXAMPLES"):
                # Tiny invented oracle examples inside the existing read-only
                # jobs mount; never copy the real task release.
                examples_fixture=fixture_dir/"oracle-examples"
                shutil.copytree(paths[1],examples_fixture)
                env["MEME_EXAMPLES"]=str(examples_fixture)
        env["MEME_SHARED"]=str(fixture_dir)
    else:
        roster=roster_dir/"roster.json"
        preflight=[*evaluator,"-m","tasks.copy_trading_modeling.seeded_roster","--shared",str(paths[0]),"--examples",str(paths[1]),
                   "--seed",str(a.seed),"--size",str(size),"--commit",commit,"--output",str(roster)]
        if not a.paper_sample:preflight+=["--no-paper-sample"]
        if not server_owned:
            subprocess.run(preflight,cwd=ROOT,check=True)
            env["MEME_ROSTER_SHA256"]=hashlib.sha256(roster.read_bytes()).hexdigest()

if server_owned:
    env["MEME_ROSTER_ORIGIN"]="server"
    env.setdefault("MEME_ROSTER_COMMIT",commit)
    if a.qualify_server_roster:
        env.update(MEME_QUERY_ARTIFACTS="1",MEME_QUERY_ROOT=str(job/"private"/"query-files"))

if real_native and not a.dry_run:
    telemetry=Path(env["MEME_AGENT_TELEMETRY"]);telemetry.mkdir(mode=0o700)
    folders=[telemetry/f"case-{i:03d}" for i in ordinals] if zero else [telemetry]
    for folder in folders:
        folder.mkdir(mode=0o700,exist_ok=True)
        for name in ("provider.jsonl","native-tools.jsonl"):
            fd=os.open(folder/name,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
        session_dir=folder if zero else job/"private"
        fd=os.open(session_dir/"session.jsonl",os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
        (session_dir/"session-files").mkdir(mode=0o700)
    # Retirement is explicitly owner-authorized and group-scoped.
    (job/"private"/"retention.json").write_text(json.dumps({
        "schema":"memebench-run-retention-v1","job_group":job.name,
        "exclusive_job_tree":job.name,
        "session_log_pattern":"private/agent-telemetry/case-*/session.jsonl" if zero else "private/session.jsonl",
        "session_files_pattern":"private/agent-telemetry/case-*/session-files" if zero else "private/session-files",
        "query_retention":"temporary per case; audit and hashes retained" if zero else "private/query-files retained",
        "retire_only_with_owner_authorization":True,"published_result_paths":[],"site_result_ids":[],
        "publication_rule":"record exact result paths and site result IDs on export; resolve them before retirement",
        "preserve_shared":["dataset releases","shared images","other job groups"]
    },indent=2)+"\n")

mcp_commit=os.environ.get("MEME_SHARED_MCP_SOURCE",commit) if env.get("MEME_SHARED_MCP_NAME") else commit
if mcp_commit!=commit:
    changed=set(subprocess.check_output(["git","diff","--name-only",mcp_commit,commit,"--",
        "tasks/copy_trading_zeroshot","tasks/copy_trading_modeling","tasks/_harbor/serve.py","tasks/_harbor/server_roster.py","tasks/_harbor/Dockerfile","tasks/input_releases.py","kaggle-kit/mount.py","kaggle-kit/compatibility/synthetic_cases.py"],cwd=ROOT,text=True).splitlines())
    # No model adapter or documentation is evaluator behavior. The only shared
    # Agent-side Python reference loop may change after the native lanes start.
    agent_only={"agent/runner.py","agent/__main__.py","agent/requirements-oauth.txt",
                "agent/auth.py","agent/transport.py","runtime/launch.py",
                "run_coin_agent.py","run_wallet_agent.py","run_timing_agent.py"}
    changed={f for f in changed if f.removeprefix("tasks/copy_trading_zeroshot/") not in agent_only
             and not f.startswith("tasks/copy_trading_modeling/agent/") and not f.endswith(".md")}
    # Compare the explicit ZeroShot evaluator/data contract, not launcher
    # or host provenance implementation syntax.
    from tasks.copy_trading_zeroshot.evaluation_identity import evaluator_identity
    old_core=evaluator_identity(root=ROOT,commit=mcp_commit)
    new_core=evaluator_identity(root=ROOT,commit=commit)
    if old_core!=new_core:
        difference=sorted(name for name in old_core.keys()|new_core.keys() if old_core.get(name)!=new_core.get(name))
        from tasks._harbor.rate_limit_recovery import (CLEAN_MCP_SOURCE, ORIGINAL_SOURCE,
                                                      ORIGINAL_ENTRY, source_equivalence)
        reviewed_shared=(mcp_commit==CLEAN_MCP_SOURCE
                         and source_equivalence(ORIGINAL_SOURCE,commit,ORIGINAL_ENTRY)
                         and set(difference)<={"tasks/copy_trading_zeroshot/harbor_batch.py","tasks/copy_trading_zeroshot/score_run.py"})
        if not (reviewed_shared and (historical_recovery or not zero)):
            raise SystemExit("Shared ZeroShot evaluator source changed: "+str(difference))
        # Exact reviewed host receipt/reconciliation changes do not affect
        # the live clean MCP's tool/data/scoring behavior. Permit this old
        # OAuth recovery and the other independent Modeling lane only.
        changed-=set(difference)
    if (transport_recovery and old_core==new_core
            and reviewed_transport_source_transition(ROOT,mcp_commit,commit)):
        changed.discard("tasks/copy_trading_zeroshot/harbor_batch.py")
    changed-={"tasks/copy_trading_zeroshot/score_run.py","tasks/copy_trading_zeroshot/evaluation_identity.py"}
    # Independent task servers can use different Modeling-only Git source while
    # the original shared image and ZeroShot server stay unchanged. No shared
    # dependency or changed ZeroShot evaluator is admitted to that old image.
    if zero:
        changed={f for f in changed if not f.startswith("tasks/copy_trading_modeling/")}
    elif changed and all(f.startswith("tasks/copy_trading_modeling/") for f in changed):
        env["MEME_MCP_LANE_SOURCE_COMMIT"]=commit
        changed.clear()
    if changed:raise SystemExit("Shared MCP evaluator source changed: "+str(sorted(changed)))
def tracked_at(revision,paths):
    return subprocess.check_output(["git","ls-tree","-r","--name-only","-z",revision,"--",*paths],cwd=ROOT).decode().split("\0")
def tracked_bytes(revision,name):
    return subprocess.check_output(["git","show",revision+":"+name],cwd=ROOT)
def build_archive(args,revision,names):
    # Stream immutable, allowlisted Git blobs; ignore other in-flight working
    # tree edits and never tar the data checkout or credential directories.
    with subprocess.Popen(["git","archive","--format=tar.gz",revision,*sorted(set(names))],cwd=ROOT,stdout=subprocess.PIPE) as src:
        build=subprocess.run(args,stdin=src.stdout)
        src.stdout.close()
        if build.returncode or src.wait():raise SystemExit("building pinned image failed")

# Only tracked evaluator sources and the explicit tiny historical identity proof pack
# enter the MCP image; full datasets and credential directories never enter build context.
inputs = tracked_at(mcp_commit,["tasks/copy_trading_zeroshot","tasks/copy_trading_modeling","tasks/input_releases.py","kaggle-kit/mount.py",
        "kaggle-kit/compatibility/synthetic_cases.py","tasks/_harbor/serve.py","tasks/_harbor/server_roster.py","tasks/_harbor/Dockerfile","LICENSE",SIGNAL_METADATA_SUPPLEMENT])
inputs = [s for s in inputs if s and "/harbor/" not in s and
          (s.endswith((".py",".json","requirements-mcp.txt","Dockerfile")) or s=="LICENSE")]
signal_proof_sha256=(examples_v2_sha if examples_release==2 else
    hashlib.sha256(tracked_bytes(mcp_commit,SIGNAL_METADATA_SUPPLEMENT)).hexdigest() if SIGNAL_METADATA_SUPPLEMENT in inputs else None)
# Fingerprint the MCP build inputs to make the stable image tag reproducible.
h = hashlib.sha256()
for s in sorted(inputs):
    h.update(s.encode()+b"\0"+hashlib.sha256(tracked_bytes(mcp_commit,s)).digest())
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
    build_archive([*args,"-f","tasks/_harbor/Dockerfile","-"],mcp_commit,inputs)

# The participant gets only tracked public executable source; no responses,
# historical results, datasets, local keys, node_modules, or host directories.
agent_source=(ORIGINAL_SOURCE if historical_recovery else
              transport_recovery["original_source"] if transport_recovery else
              codex_completion_recovery["canonical_repair_source"] if codex_completion_recovery else commit)
def participant_archive_inputs(source):
    selected = tracked_at(source,[
    "tasks/copy_trading_zeroshot","tasks/copy_trading_modeling/agent","tasks/_harbor/participant.py","tasks/_harbor/outcome.py","tasks/_harbor/provider-block.mjs","tasks/_harbor/provider_block.py","tasks/_harbor/session-log.mjs","tasks/_harbor/session_log.py","tasks/input_releases.py",
    "benchmarks/copy_trading_zeroshot/_shared",
    "benchmarks/copy_trading_zeroshot/simple-agent+GPT-6-Luna-Medium",
    "benchmarks/copy_trading_zeroshot/simple-agent+GPT-6.2-Sol-Medium/config.json",
    "benchmarks/copy_trading_zeroshot/simple-agent+GPT-6.3-Astra-Medium/config.json",
    "benchmarks/copy_trading_zeroshot/codex-sdk+GPT-6-Luna-Medium",
    "benchmarks/copy_trading_zeroshot/pi-agent-session+GPT-6-Luna-Medium",
    "benchmarks/copy_trading_modeling/simple-agent+GPT-6-Luna-Medium",
    "benchmarks/copy_trading_modeling/simple-agent+GPT-6.1-Terra-Medium/config.json",
    "benchmarks/copy_trading_modeling/pi-agent-session+GPT-6-Luna-Medium",
    "benchmarks/copy_trading_modeling/codex-sdk+GPT-6-Luna-Medium","package.json","package-lock.json",
    *([] if historical_recovery else ["tasks/_harbor/native_profile.py","tasks/_harbor/native-profile.mjs",
        "tasks/_harbor/native-models.json","tasks/_harbor/step5-provider.mjs",
        *[str(profile_path(task,harness,model)) for task in TASKS for harness in HARNESSES for model in MODELS]])])
    selected = [f for f in selected if f and "/harbor/" not in f and
    not any(x in f for x in ("/v8-","/v9-","/fixture/","/reports/","/test_preflight.py",".test.mjs")) and (f.endswith((".py",".json",".mjs",".sh",".Dockerfile")) or (f.startswith("tasks/copy_trading_modeling/agent/") and f.endswith((".txt",".md"))))]
    selected = participant_sources(selected)
    # Host-only Harbor orchestration edits do not rebuild participant layers.
    selected += ["tasks/_harbor/participant.py"]
    return selected

agent_inputs=participant_archive_inputs(agent_source)
if transport_recovery and transport_recovery["continued"]:
    from tasks._harbor.provider_recovery import exact_agent_archive_transition
    exact_agent_archive_transition(ROOT,agent_source,commit,
        [*agent_inputs,"tasks/_harbor/agent.Dockerfile"],
        [*participant_archive_inputs(commit),"tasks/_harbor/agent.Dockerfile"],{})
if codex_completion_recovery:
    from tasks._harbor.provider_recovery import exact_agent_archive_transition
    original=codex_completion_recovery["original_source"]
    archive_changes=exact_agent_archive_transition(ROOT,original,agent_source,
        [*participant_archive_inputs(original),CODEX_DOCKERFILE_PATH],
        [*agent_inputs,CODEX_DOCKERFILE_PATH],
        {CODEX_DRAIN_PATH:(CODEX_DRAIN_OLD_SHA,CODEX_DRAIN_NEW_SHA),
         CODEX_DOCKERFILE_PATH:(CODEX_DOCKERFILE_OLD_SHA,CODEX_DOCKERFILE_PIN_SHA)})
    codex_completion_recovery["participant_archive_changes"]=archive_changes
agent_hash=hashlib.sha256()
for name in sorted(set(agent_inputs)):
    agent_hash.update(name.encode()+b"\0"+hashlib.sha256(tracked_bytes(agent_source,name)).digest())
agent_hash.update(tracked_bytes(agent_source,"tasks/_harbor/agent.Dockerfile"))
agent_target={"codex-sdk":"luna-codex","pi-agent-session":"luna-pi","simple-agent":"luna-simple"}.get(a.agent,"oracle") if real_native else "oracle"
legacy_agent_image={"luna-codex":"memebench-agent:codex","luna-pi":"memebench-agent:pi","luna-simple":"memebench-agent:simple"}.get(agent_target,"memebench-agent:local")
if historical_recovery:
    legacy_agent_image="memebench-agent:simple-luna-recovery-86859c78"
agent_hash.update(str(os.getuid()).encode()+b":"+str(os.getgid()).encode()+b":"+agent_target.encode())
agent_image=(native_agent_image_ref(legacy_agent_image,agent_hash.hexdigest(),
    prior=prior if a.resume else None,
    reviewed=bool(historical_recovery or (transport_recovery and not transport_recovery["source_addressed"])
                  or codex_completion_recovery))
    if real_native else legacy_agent_image)
source_addressed=agent_image!=legacy_agent_image
bound_agent_id=None
def build_agent(args):
    build_archive([*args,"-f","tasks/_harbor/agent.Dockerfile","--target",agent_target,"--build-arg",f"AGENT_UID={os.getuid()}","--build-arg",f"AGENT_GID={os.getgid()}","-"],agent_source,[*agent_inputs,"tasks/_harbor/agent.Dockerfile"])

agent_dockerfile = ROOT/"tasks/_harbor/agent.Dockerfile"
if not a.dry_run or a.qualify_server_roster:
    with contextlib.ExitStack() as stack:
        if env.get("MEME_SHARED_MCP_NAME"):
            lock=stack.enter_context((Path(env["MEME_SHARED_MCP_JOB_ROOT"])/".image-build.lock").open("a"))
            fcntl.flock(lock,fcntl.LOCK_EX)
        if transport_recovery:
            # The stopped trial's immutable participant and physical evaluator
            # must still exist. Never silently rebuild or substitute either.
            original=transport_recovery["resources"]
            if not (meta(agent_image,"{{.Id}}")==original["main"]["image_id"]
                    and meta(agent_image,'{{index .Config.Labels "'+LABEL+'"}}')==agent_hash.hexdigest()
                    and meta("memebench-mcp:local","{{.Id}}")==original["mcp-server"]["image_id"]
                    and meta("memebench-mcp:local",'{{index .Config.Labels "'+LABEL+'"}}')==h.hexdigest()):
                raise SystemExit("Reviewed tool-transport recovery requires its original immutable images")
            if source_addressed:
                if original["main"]["image_id"]!=prior["agent_image_id"]:
                    raise SystemExit("Reviewed source-addressed participant differs from its original plan")
                bound_agent_id=original["main"]["image_id"]
            if transport_recovery["continued"]:
                # The first coordinator has ended. The second distinct fault
                # can use a freshly owned physical MCP, never an unrelated
                # running peer. No rebuild or mutable tag substitution.
                from tasks._harbor.provider_recovery import verify_retired_transport_mcp
                containers=[json.loads(line) for line in subprocess.check_output(
                    ["docker","ps","-a","--no-trunc","--format","{{json .}}"],text=True).splitlines()]
                verify_retired_transport_mcp(containers,original["mcp-server"]["container_id"],env["MEME_SHARED_MCP_NAME"])
            else:
                running=json.loads(subprocess.check_output(["docker","inspect",env["MEME_SHARED_MCP_NAME"]],text=True))[0]
                if not (running["State"]["Running"] and running["Id"]==original["mcp-server"]["container_id"]
                        and running["Image"]==original["mcp-server"]["image_id"]):
                    raise SystemExit("Reviewed tool-transport recovery requires its original physical evaluator")
        else:
            if codex_completion_recovery:
                original=codex_completion_recovery["resources"]
                running=json.loads(subprocess.check_output(["docker","inspect",env["MEME_SHARED_MCP_NAME"]],text=True))[0]
                if not (running["State"]["Running"] and running["Id"]==original["mcp-server"]["container_id"]
                        and running["Image"]==original["mcp-server"]["image_id"]
                        and meta("memebench-mcp:local","{{.Id}}")==original["mcp-server"]["image_id"]
                        and meta("memebench-mcp:local",'{{index .Config.Labels "'+LABEL+'"}}')==h.hexdigest()):
                    raise SystemExit("Reviewed Codex recovery requires its original physical evaluator")
            ensure_image("memebench-mcp:local", h.hexdigest(), build_mcp)
            if source_addressed:
                bound_agent_id=ensure_source_agent_image(agent_image,legacy_agent_image,agent_hash.hexdigest(),
                    meta=meta,build=build_agent,
                    tag=lambda image_id,ref:subprocess.run(["docker","tag",image_id,ref],check=True),
                    required_id=prior["agent_image_id"] if a.resume else None)
            else:
                ensure_image(agent_image, agent_hash.hexdigest(), build_agent)

# For every fresh actual cohort the MCP service, not this host runner,
# owns the sole deterministic queue. Start it before any timed Agent exists.
early_mcp=contextlib.ExitStack()
atexit.register(early_mcp.close)
if server_owned:
    early_mcp.enter_context(start_mcp(env,job_name,real=real_native,task=a.task))
    if not env.get("MEME_ROSTER_SHA256") or not env.get("MEME_SERVER_ROSTER_ADMISSION_SHA256") or not roster.is_file():
        raise SystemExit("Missing authoritative MCP roster admission")
    if transport_recovery and transport_recovery["continued"]:
        from tasks._harbor.provider_recovery import verify_new_transport_mcp
        from tasks._harbor.resources import cgroup_limits
        running=json.loads(subprocess.check_output(["docker","inspect",env["MEME_SHARED_MCP_NAME"]],text=True))[0]
        receipt=verify_new_transport_mcp(running,transport_recovery["resources"],
            env["MEME_SHARED_MCP_JOB_ROOT"],cgroup_limits(running["State"]["Pid"]))
        receipt.update(roster_sha256=env["MEME_ROSTER_SHA256"],server_roster_admission_sha256=env["MEME_SERVER_ROSTER_ADMISSION_SHA256"],
            retained_lineage_sha256=transport_recovery["continued"]["retained_lineage_sha256"])
        if "predecessor" in transport_recovery["continued"]:
            receipt["previous_transport_recovery"]=transport_recovery["continued"]["predecessor"]
        else:
            receipt["verified_readonly_page_replay"]=transport_recovery["continued"]["verified_readonly_page_replay"]
        receipt_path=Path(env["MEME_JOB_EVIDENCE"])/"transport-recovery-admission.json"
        receipt_path.write_text(json.dumps(receipt,sort_keys=True,separators=(",",":"))+"\n")
        transport_recovery["continued"]["new_mcp_container_id"]=receipt["new_mcp"]["container_id"]
        transport_recovery["continued"]["new_mcp_admission_sha256"]=hashlib.sha256(receipt_path.read_bytes()).hexdigest()

def active_mcp():
    return early_mcp if server_owned else start_mcp(env,job_name,real=real_native,task=a.task)

def bind_roster(plan,doc):
    plan["dataset"]=doc["dataset"]
    if server_owned:
        plan.update(roster_origin="mcp-server",server_roster_admission_sha256=env["MEME_SERVER_ROSTER_ADMISSION_SHA256"])
    elif a.dry_run:
        plan["roster_origin"]="offline-qualification"
    return plan

def bind_agent_image(plan):
    if source_addressed:
        plan.update(agent_image_ref=agent_image,agent_source_commit=agent_source,
                    agent_source_sha256=agent_hash.hexdigest())
        if bound_agent_id is not None:plan["agent_image_id"]=bound_agent_id

def verify_agent_image():
    if source_addressed:
        observed=json.loads((job/"resources.json").read_text())
        verify_source_agent_resources(observed,bound_agent_id)
        if transport_recovery and transport_recovery["continued"]:
            trials=list(observed.get("trials",{}).values())
            if not trials or any(t.get("mcp-server",{}).get("container_id")!=transport_recovery["continued"]["new_mcp_container_id"]
                    or t.get("mcp-server",{}).get("image_id")!=transport_recovery["resources"]["mcp-server"]["image_id"] for t in trials):
                raise SystemExit("Observed continuation evaluator differs from its new physical admission")

def harbor_cmd(path):
    cmd = [harbor,"run","-p",str(path),"-a",a.agent,"-n","1","-r","0","--job-name",job_name,"-o",str(jobs)]
    if a.model: cmd += ["-m", a.model]
    if effort: cmd += ["--ak", "reasoning_effort="+effort]
    return cmd

if zero:
    retry_job=None
    with tempfile.TemporaryDirectory(prefix="native-taskset-",dir=jobs) as directory:
        dataset = Path(directory)/"tasks"
        plan = prepare(task_dir,dataset,ordinals,seed=a.seed,size=size,synthetic=smoke,persistent=True,provider=real_native, agent_image=agent_image, agent_auth=real_native,query_files=real_native,egress=compose_egress(json.loads(env.get("MEME_PROVIDER_ROUTES","{}"))))
        plan["commit"] = commit
        if historical_recovery:
            plan.update(agent_source_commit=agent_source,agent_source_sha256=agent_hash.hexdigest(),
                        historical_recovery_original_job=a.resume.resolve(strict=True).name,
                        historical_recovery_review_sha256=hashlib.sha256(
                            (a.resume/"private/provider-infrastructure-review.json").read_bytes()).hexdigest(),
                        historical_recovery_clean_mcp_source=CLEAN_MCP_SOURCE)
            if not a.dry_run:
                plan["agent_image_id"]=meta(agent_image,"{{.Id}}")
        if transport_recovery:
            original=transport_recovery["resources"]
            plan.update(agent_source_commit=agent_source,agent_source_sha256=agent_hash.hexdigest(),
                        agent_image_id=original["main"]["image_id"],
                        transport_recovery_original_job=transport_recovery["review"]["job"],
                        transport_recovery_review_sha256=transport_recovery["review"]["review_sha256"],
                        transport_recovery_mcp_source=transport_recovery["mcp_source"],
                        transport_recovery_mcp_image_id=original["mcp-server"]["image_id"],
                        transport_recovery_mcp_container_id=original["mcp-server"]["container_id"])
            if transport_recovery["continued"]:
                plan["transport_recovery_continuation"]=transport_recovery["continued"]
        if codex_completion_recovery:
            recovery=codex_completion_recovery
            review=recovery["review"]
            original=recovery["resources"]
            plan.update(agent_source_commit=agent_source,agent_source_sha256=agent_hash.hexdigest(),
                        codex_parent_completion_recovery={
                            "original_job":recovery["job"],"item":review["item"],"trial_id":review["trial_id"],
                            "review_sha256":review["review_sha256"],"original_source":recovery["original_source"],
                            "canonical_repair_source":recovery["canonical_repair_source"],
                            "participant_archive_changes":recovery["participant_archive_changes"],
                            "original_agent_image_id":original["main"]["image_id"],
                            "original_mcp_source":recovery["mcp_source"],
                            "original_mcp_image_id":original["mcp-server"]["image_id"],
                            "original_mcp_container_id":original["mcp-server"]["container_id"],
                            "original_roster_admission_sha256":review["server_roster_admission_sha256"],
                            "retained_lineage_sha256":review["retained_lineage_sha256"],
                            "retained_meter_set_sha256":review["retained_meter_set_sha256"],
                            "diagnostic_attempt_usage":review["reported_usage"],
                            "diagnostic_attempt_agent_seconds":review["previous_agent_seconds"],
                            "unmetered_specialist_requests":review["unmetered_specialist_requests"],
                            "failed_terminal_usage":review["failed_terminal_usage"]})
            if not a.dry_run:
                plan["agent_image_id"]=meta(agent_image,"{{.Id}}")
        plan.update(projection,signal_identity_policy=SIGNAL_IDENTITY_POLICY,signal_metadata_proof_sha256=signal_proof_sha256)
        if real_native:
            plan.update(configuration=str(entry.relative_to(ROOT)),requested_model=a.model,harness=a.agent,reasoning_effort=effort)
            digest=hashlib.sha256((task_dir/"instruction.md").read_bytes()).hexdigest()
            assert all(c["sha256"]["instruction.md"]==digest for c in plan["cases"])
            plan.update(evaluation_protocol=DIRECT_PROTOCOL,task_instruction_version=TASK_PROMPT_VERSION,task_instruction_sha256=digest,provider_block_policy=PROVIDER_BLOCK_POLICY)
            if a.resume:
                previous=json.loads((a.resume/"batch-plan.json").read_text())
                if any(previous.get(k)!=plan[k] for k in ("task_instruction_version","task_instruction_sha256")):
                    raise SystemExit("Cannot resume with a different task instruction")
        if not smoke:
            data = json.loads(roster.read_text())
            bind_roster(plan,data)
            plan.update(queue_sha256=data["queue_sha256"],roster_sha256=env["MEME_ROSTER_SHA256"],paper_sample=data["paper_only"],
                        official_cohort=data["release"] is not None)
        if real_native:
            plan["network_policy"]="native-provider-ipv4-https-and-mcp"
            if a.model=="step-5":plan.update(auth_mode=selected_auth,provider=profile["provider"],provider_base_url=profile["provider_base_url"])
        if env.get("MEME_SHARED_MCP_NAME"):
            plan["execution_topology"]="two-agents-shared-mcp"
            plan["mcp_source_commit"]=mcp_commit
        bind_agent_image(plan)
        (job/"batch-plan.json").write_text(json.dumps(plan,indent=2)+"\n")
        native = {"job_name":job_name,"jobs_dir":str(jobs),"n_attempts":1,"n_concurrent_trials":1,
                  "retry":{"max_retries":0},
                  "agents":[{"name":a.agent,"model_name":a.model,
                             "kwargs":{"reasoning_effort":effort} if effort else {}}],
                  "tasks":[{"path":str(dataset/c["task"])} for c in plan["cases"]]}
        native["environment"]={"import_path":"tasks._harbor.persistent:PersistentMCP"}
        if real_native:
            native["agents"]=[{"import_path":"tasks._harbor.harbor_agent:LunaHarness","model_name":a.model,"kwargs":{"harness":a.agent,"runtime_auth_file":auth_rel,"task_instruction_version":TASK_PROMPT_VERSION,"task_instruction_sha256":digest}}]
        native_path = job/"native-job-input.json"
        native_path.write_text(json.dumps(native,indent=2)+"\n")
        subprocess.run([*evaluator,"-c",
                        "import sys;from pathlib import Path;from harbor.models.job.config import JobConfig; "
                        "from harbor.models.task.task import Task; "
                        "cfg=JobConfig.model_validate_json(Path(sys.argv[1]).read_text()); "
                        "tasks=[Task(c.path) for c in cfg.tasks]; "
                        "assert len(tasks)==int(sys.argv[2]) and cfg.n_concurrent_trials==1; "
                        "import hashlib; kw=cfg.agents[0].kwargs; assert 'task_instruction_sha256' not in kw or all(hashlib.sha256(t.instruction.encode()).hexdigest()==kw['task_instruction_sha256'] for t in tasks); "
                        "print('Native task descriptors:',len(tasks))",
                        str(native_path),str(len(ordinals))],check=True,cwd=ROOT)
        if a.dry_run:
            early_mcp.close()
            print("Dry run verified: "+str(job/"batch-plan.json"))
        else:
            if historical_recovery:
                marker=a.resume.resolve(strict=True)/"private/ordinary-rate-recovery-dispatched.json"
                with marker.open("x") as f:
                    json.dump({"job":str(job),"agent_source_commit":agent_source,
                               "plan_sha256":hashlib.sha256((job/"batch-plan.json").read_bytes()).hexdigest(),
                               "review_sha256":plan["historical_recovery_review_sha256"]},f,indent=2)
                    f.write("\n")
            if transport_recovery:
                with transport_recovery["marker"].open("x") as f:
                    json.dump({"job":str(job),"agent_source_commit":agent_source,
                               "agent_image_id":plan["agent_image_id"],
                               "plan_sha256":hashlib.sha256((job/"batch-plan.json").read_bytes()).hexdigest(),
                               "review_sha256":plan["transport_recovery_review_sha256"]},f,indent=2)
                    f.write("\n")
            if codex_completion_recovery:
                with codex_completion_recovery["marker"].open("x") as f:
                    json.dump({"job":str(job),"agent_source_commit":agent_source,
                               "agent_image_id":plan["agent_image_id"],
                               "plan_sha256":hashlib.sha256((job/"batch-plan.json").read_bytes()).hexdigest(),
                               "review_sha256":plan["codex_parent_completion_recovery"]["review_sha256"]},f,indent=2)
                    f.write("\n")
            try:
                with active_mcp():
                    run_observed([harbor,"run","-c",str(native_path)],env,task_dir,job,expected_trials=len(ordinals))
                    verify_agent_image()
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
                    from meter import summarize, identity_evidence
                    meter_paths=list(job.glob("*__*/artifacts/evidence/provider.jsonl"))
                    measured=summarize(meter_paths)
                    # A complete batch of nothing but verified blocks has no returned
                    # identity. Every individual request still binds the exact model.
                    from tasks.copy_trading_zeroshot.harbor_batch import participant_receipt
                    try:identity=identity_evidence(measured,a.agent,a.model)
                    except ValueError:
                        folders=[d for d in job.glob("case-*__*") if (d/"result.json").is_file()]
                        receipts=[participant_receipt(d,selected_auth,harness=a.agent,model=a.model,block_policy=PROVIDER_BLOCK_POLICY) for d in folders]
                        if (len(receipts)!=len(ordinals) or not all(r and r.get("reason")=="provider_blocked" for r in receipts)
                                or measured.get("models") or measured.get("native_turns_completed",0)):
                            raise
                        identity=None
                    metadata={"configuration":str(entry.relative_to(ROOT)),"system":{
                        "provider":profile.get("provider","openai-codex"),"requested_model":a.model,"returned_model":identity,
                        "server_revision":None,"harness":a.agent,"harness_version":
                        "0.174.0" if a.agent=="codex-sdk" else "1.8.0",
                        "reasoning_effort":effort,"auth_mode":selected_auth,"evaluation_protocol":DIRECT_PROTOCOL,
                        "task_instruction_version":TASK_PROMPT_VERSION,"task_instruction_sha256":digest,"signal_identity_policy":SIGNAL_IDENTITY_POLICY,"signal_metadata_proof_sha256":signal_proof_sha256,**projection}}
                    if server_owned:
                        metadata["system"]["server_roster_admission_sha256"]=env["MEME_SERVER_ROSTER_ADMISSION_SHA256"]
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
                 "--recover-provider-failed","--evidence-projection",a.evidence_projection,*(["--no-paper-sample"] if not a.paper_sample else [])])
else:
    # One native Harbor task/trial contains the whole fit and live trajectory.
    modeling_prompt_version="paper-aligned-copy-pnl-v6-modeling-dynamic-t"
    modeling_protocol="local-query-artifact-native-direct-pnl-v6-modeling-dynamic-t"
    with tempfile.TemporaryDirectory(prefix="native-modeling-",dir=jobs) as directory:
        task=Path(directory)/"harbor"
        shutil.copytree(task_dir,task)
        manifest=task/"task.toml"
        text=manifest.read_text().replace("timeout_sec = 7800.0",f"timeout_sec = {1800+30*size}.0",1).replace('docker_image = "memebench-agent:local"',f'docker_image = "{agent_image}"')
        if real_native:
            text=text.replace('artifacts = [{source="/evidence/result.json",service="mcp-server"}]',
                 'artifacts = [{source="/evidence/result.json",service="mcp-server"},{source="/tmp/memebench-provider.jsonl",destination="evidence/provider.jsonl",service="main"},{source="/tmp/memebench-native-tools.jsonl",destination="agent/native-tools.jsonl",service="main"}]')
        manifest.write_text(text)
        prompt=task/"instruction.md";prompt.write_text(prompt.read_text().replace("{{SEED}}",str(a.seed)).replace("{{SIZE}}",str(size)).replace("{{FIT_SECONDS}}","1800").replace("{{LIVE_SECONDS}}",str(30*size)))
        digest=hashlib.sha256(prompt.read_bytes()).hexdigest()
        verifier=task/"tests/test.sh";verifier.write_text(verifier.read_text().replace("expected_size=200",f"expected_size={size}",1))
        compose=task/"environment/docker-compose.yaml"
        if real_native:
            yml=compose.read_text().replace("internal: true","internal: false").replace("    depends_on:", """      - type: bind
        source: ${MEME_AUTH_FILE:?}
        target: /run/memebench/native-auth.json
        read_only: true
        bind: {create_host_path: false}
      - type: bind
        source: ${MEME_AGENT_TELEMETRY:?}/provider.jsonl
        target: /tmp/memebench-provider.jsonl
        bind: {create_host_path: false}
      - type: bind
        source: ${MEME_AGENT_TELEMETRY:?}/native-tools.jsonl
        target: /tmp/memebench-native-tools.jsonl
        bind: {create_host_path: false}
      - type: bind
        source: ${MEME_AGENT_TELEMETRY:?}/../session.jsonl
        target: /tmp/memebench-session.jsonl
        bind: {create_host_path: false}
      - type: bind
        source: ${MEME_AGENT_TELEMETRY:?}/../session-files
        target: /tmp/memebench-session-files
        bind: {create_host_path: false}
    depends_on:""")
            compose.write_text(yml)
        yml=compose.read_text().split("    depends_on:",1)[0]
        yml=yml.replace("    networks: [evidence]\n","    networks: [evidence]\n"+compose_egress(json.loads(env.get("MEME_PROVIDER_ROUTES","{}"))),1)
        compose.write_text(yml+"""networks:
  evidence:
    external: true
    name: ${MEME_EVIDENCE_NETWORK:?}
""")
        native={"job_name":job_name,"jobs_dir":str(jobs),"n_attempts":1,"n_concurrent_trials":1,"retry":{"max_retries":0},
                "agents":[{"name":"oracle"}] if smoke else [{"import_path":"tasks._harbor.harbor_agent:LunaModelingHarness","model_name":a.model,"kwargs":{"harness":a.agent,"seed":a.seed,"size":size,"runtime_auth_file":auth_rel,"task_instruction_version":modeling_prompt_version,"task_instruction_sha256":digest}}],"tasks":[{"path":str(task)}]}
        native["environment"]={"import_path":"tasks._harbor.persistent:PersistentMCP"}
        native_path=job/"native-job-input.json";native_path.write_text(json.dumps(native,indent=2)+"\n")
        plan={"schema":"memebench-native-modeling-plan-v1","commit":commit,"seed":a.seed,"size":size,"fit_seconds":1800,
              "shared_live_seconds":30*size,"agent_timeout_seconds":1800+30*size,"native_trials":1,"synthetic":smoke,
              "history_policy":"progressive-asof-current-signal-v1","history_pagination_policy":"asof-time-ordered-keyset-v1",**projection,
              "signal_identity_policy":SIGNAL_IDENTITY_POLICY,"signal_metadata_proof_sha256":signal_proof_sha256,
              "configuration":str(entry.relative_to(ROOT)),"paper_sample":a.paper_sample,"roster_sha256":env["MEME_ROSTER_SHA256"],
              "artifact_hashes":{str(f.relative_to(task)):hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(task.rglob("*")) if f.is_file()}}
        if not smoke:
            doc=json.loads(roster.read_text());bind_roster(plan,doc);plan.update(cutoff=doc["cutoff"],ordered_identity_sha256=doc["ordered_identity_sha256"],evaluation_protocol=modeling_protocol,task_instruction_version=modeling_prompt_version,task_instruction_sha256=digest,provider_block_policy="explicit-provider-block-v1-stop-persistent")
        if real_native:
            plan["network_policy"]="native-provider-ipv4-https-and-mcp"
            if a.model=="step-5":plan.update(auth_mode=selected_auth,provider=profile["provider"],provider_base_url=profile["provider_base_url"])
        if env.get("MEME_SHARED_MCP_NAME"):
            plan["execution_topology"]="two-agents-shared-mcp"
            plan["mcp_source_commit"]=env.get("MEME_MCP_LANE_SOURCE_COMMIT",mcp_commit)
            if "MEME_MCP_LANE_SOURCE_COMMIT" in env:
                plan["mcp_image_source_commit"]=mcp_commit
        bind_agent_image(plan)
        (job/"batch-plan.json").write_text(json.dumps(plan,indent=2)+"\n")
        subprocess.run([*evaluator,"-c","import sys;from pathlib import Path;from harbor.models.job.config import JobConfig;from harbor.models.task.task import Task;cfg=JobConfig.model_validate_json(Path(sys.argv[1]).read_text());assert len(cfg.tasks)==1 and cfg.n_concurrent_trials==1;t=Task(cfg.tasks[0].path);import hashlib;kw=cfg.agents[0].kwargs;assert 'task_instruction_sha256' not in kw or hashlib.sha256(t.instruction.encode()).hexdigest()==kw['task_instruction_sha256']",str(native_path)],check=True,cwd=ROOT)
        if a.dry_run:
            early_mcp.close()
            print("Dry run verified: "+str(job/"batch-plan.json"));sys.exit(0)
        with active_mcp():
            if "MEME_MCP_LANE_SOURCE_COMMIT" in env:
                lane_source=json.loads((evidence/"lane-config.json").read_text())
                if lane_source["MEME_MCP_SERVICE_SOURCE_COMMIT"]!=plan["mcp_source_commit"]:
                    raise SystemExit("Modeling lane source receipt differs from its declared Git pin")
                plan["mcp_service_source_sha256"]=lane_source["MEME_MCP_SERVICE_SOURCE_SHA256"]
                (job/"batch-plan.json").write_text(json.dumps(plan,indent=2)+"\n")
            run_observed([harbor,"run","-c",str(native_path)],env,task_dir,job)
            verify_agent_image()
    trial, = job.glob("*/result.json");rec=json.loads(trial.read_text())
    reward=(rec.get("verifier_result") or {}).get("rewards") or {}
    if rec.get("exception_info") or reward.get("scored_cases")!=size:
        raise SystemExit(f"Incomplete Modeling native trial: {trial}")
    receipt=json.loads((evidence/"result.json").read_text())
    if receipt.get("server_roster_admission_sha256")!=plan.get("server_roster_admission_sha256"):
        raise SystemExit("Verified Modeling server roster receipt differs")
    if receipt["decisions"]!=size or receipt["fit_limit_seconds"]!=1800 or receipt["shared_live_limit_seconds"]!=30*size or any(receipt.get(k)!=plan[k] for k in ("signal_identity_policy","signal_metadata_proof_sha256","history_pagination_policy","evidence_projection","evidence_projection_sha256")):
        raise SystemExit("Verified Modeling receipt disagrees with the requested cohort")
    result={"plan":plan,"receipt":receipt,"resource_limits_verified":json.loads((job/"resources.json").read_text())["resource_limits_verified"],"trial_id":rec["id"]}
    if real_native:
        from meter import summarize,identity_evidence
        usage=summarize([trial.parent/"artifacts/evidence/provider.jsonl"])
        returned=identity_evidence(usage,a.agent,a.model)
        if usage.get("successful_http_without_terminal",0) or usage.get("native_turns_missing",0):
            print("Some native observation units lack terminal usage; report separately")
        (job/"provider-summary.json").write_text(json.dumps(usage,indent=2))
        result["provider_usage"]=usage
        result["provider_identity"]={"requested_model":a.model,"returned_model":returned,"transport":"native-direct"}
    (job/"batch-result.json").write_text(json.dumps(result,indent=2)+"\n")
    print(f"{'Synthetic' if smoke else 'Modeling'} native replay verified: {trial}")
