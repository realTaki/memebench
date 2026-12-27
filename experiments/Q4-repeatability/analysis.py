"""Compare three independent native receipts, replaying with the existing scorer.

Input artifacts remain private. No provider call, new inference, task runner,
or modification of any completed run is performed here.
"""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
from hashlib import sha256
from itertools import combinations
import json
import math
import re
from pathlib import Path
from statistics import pstdev
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from tasks.copy_trading_zeroshot.score_run import FIELDS, replay_metrics
from tasks.copy_trading_zeroshot.release import dataset_identity, verify_files, COHORTS
from tasks.copy_trading_zeroshot.inputs import TASK_FILENAME
from tasks._harbor.resources import verified as verify_resource_limits

DESIGN = json.loads((HERE / "manifest.json").read_text())


def need(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    raw = path.read_bytes()
    return json.loads(raw), sha256(raw).hexdigest()


def source_bytes(commit, path):
    return subprocess.check_output(["git", "show", f"{commit}:{path}"], cwd=ROOT)


def source_signature(commit, config):
    """Same executable source despite a Q4-only documentation commit.

    Include canonical task/evaluator/Harbor code, dependency locks, and both
    task-specific and shared implementations of this model/Harness.
    """
    path = Path(config)
    name = path.parent.name
    selected = ["tasks", "package.json", "package-lock.json",
                "kaggle-kit/mount.py", "kaggle-kit/compatibility/synthetic_cases.py",
                "benchmarks/copy_trading_zeroshot/_shared"]
    for task in DESIGN["conditions"]:
        prefix = Path("benchmarks") / task / name
        paths = subprocess.check_output(["git", "ls-tree", "-r", "--name-only", commit,
                                         "--", str(prefix)], cwd=ROOT, text=True).splitlines()
        # Runtime source lives at the profile root and agent/; historical
        # result directories aren't part of the built participant image.
        selected.extend(f for f in paths
                        if (len(Path(f).relative_to(prefix).parts) == 1 and Path(f).suffix in (".py",".mjs",".sh",".json",".toml",".Dockerfile"))
                        or Path(f).relative_to(prefix).parts[0] == "agent")
    tree = subprocess.check_output(["git", "ls-tree", "-r", "-z", commit,
                                    "--", *sorted(set(selected))], cwd=ROOT)
    return sha256(tree).hexdigest()


def design_value(task, key):
    return DESIGN["conditions"][task].get(key, DESIGN.get(key))


def verify_prompt(task, plan):
    condition = DESIGN["conditions"][task]
    need(plan["task_instruction_version"] == design_value(task, "task_instruction_version"),
         "Wrong Q4 task instruction version")
    need(plan["task_instruction_sha256"] == condition["task_instruction_sha256"],
         "Task instruction was not the frozen instruction")
    raw = source_bytes(plan["commit"], f"tasks/{task}/harbor/instruction.md")
    need(sha256(raw).hexdigest() == condition["task_instruction_template_sha256"],
         "Pinned task template differs from the frozen source")
    if task == "copy_trading_modeling":
        # Native run.py renders these four placeholders from the fixed cohort.
        raw = (raw.decode().replace("{{SEED}}", str(DESIGN["seed"]))
               .replace("{{SIZE}}", str(design_value(task,"size")))
               .replace("{{FIT_SECONDS}}", str(condition["fit_seconds"]))
               .replace("{{LIVE_SECONDS}}", str(condition["shared_live_seconds"]))).encode()
    need(sha256(raw).hexdigest() == plan["task_instruction_sha256"],
         "Pinned source does not reproduce the recorded instruction")
    minimum = design_value(task, "minimum_execution_source_commit")
    need(isinstance(minimum,str) and len(minimum)==40, "Q4 execution source is not yet qualified")
    need(subprocess.run(["git", "merge-base", "--is-ancestor",
                         minimum, plan["commit"]],
                        cwd=ROOT, check=False).returncode == 0,
         "Execution source predates the task-specific qualified prompt/evaluator and session logging condition")


def verify_signal_metadata(task, plan, receipt):
    """Bind issued metadata to its exact release: V1 Git pack or V2 Parquet."""
    policy = design_value(task,"signal_identity_policy")
    proof = design_value(task,"signal_metadata_proof_sha256")
    need(isinstance(proof,str) and len(proof)==64, "Q4 metadata proof pack is not frozen")
    for record in (plan, receipt):
        need(record.get("signal_identity_policy")==policy and record.get("signal_metadata_proof_sha256")==proof,
             "Signal identity policy/proof pack differs from the frozen task condition")
    if design_value(task,"metadata_proof_kind")=="versioned-examples-parquet":
        # V2's proof is the actual numbered Parquet byte digest, not a private
        # source sidecar. verify_task_mount below calls the canonical release
        # verifier, which reads the full V2 digest before any score replay.
        need(plan.get("dataset")==design_value(task,"dataset"),
             "V2 metadata proof requires the exact numbered task dataset")
        return {"signal_identity_policy":policy, "signal_metadata_proof_sha256":proof}
    # The launcher hashes the immutable pack included in the actual evaluator
    # image; a shared Modeling lane can have a separate service-source pin.
    source = plan.get("mcp_image_source_commit",plan.get("mcp_source_commit",plan["commit"]))
    try:
        raw = source_bytes(source, design_value(task,"signal_metadata_proof_path"))
    except subprocess.CalledProcessError as exc:
        raise ValueError("Pinned evaluator source does not contain the task proof pack") from exc
    need(sha256(raw).hexdigest()==proof, "Pinned evaluator proof pack bytes differ from the task receipt")
    return {"signal_identity_policy":policy, "signal_metadata_proof_sha256":proof}



def verify_task_mount(task, shared, examples):
    version = design_value(task,"dataset")["task"]["version"]
    actual_version = verify_files(shared,examples)
    need(actual_version==version and dataset_identity(actual_version)==design_value(task,"dataset"),
         "Mounted dataset is not the exact Q4 task release")
    if version==2:
        from tasks.copy_trading_zeroshot.release import EXAMPLES_V2_SHA256
        need(EXAMPLES_V2_SHA256==design_value(task,"signal_metadata_proof_sha256"),
             "Canonical V2 full-file digest differs from frozen Q4 proof")
    return version


def verify_server_roster(task, job, plan, receipt, roster):
    """Verify actual MCP-authored roster and admission; never redraw it."""
    origin = plan.get("roster_origin")
    lane, _ = read(job/"private/mcp-evidence/lane-config.json")
    required = design_value(task,"roster_origin") == "mcp-server"
    transition = DESIGN.get("server_roster_source_commit")
    if transition is not None:
        required = required or subprocess.run(["git","merge-base","--is-ancestor",transition,plan["commit"]],
                                              cwd=ROOT,check=False).returncode==0
    if origin != "mcp-server":
        need(not required and origin is None and plan.get("server_roster_admission_sha256") is None
             and receipt.get("server_roster_admission_sha256") is None and lane.get("MEME_ROSTER_ORIGIN") is None,
             "Missing actual MCP server roster admission")
        return {"roster_origin":"legacy-host"}
    # The native helper verifies the roster bytes against admission content.
    # This is the same authority used by the Harbor host and MCP, not a Q4 sampler.
    from tasks._harbor.server_roster import read_admission
    zero = task.endswith("zeroshot")
    binding = roster["commit" if zero else "canonical_commit"]
    need(binding==plan["commit"] and lane.get("MEME_ROSTER_ORIGIN")=="server"
         and lane.get("MEME_ROSTER_COMMIT")==binding,
         "Server roster commit/lane identity differs")
    env={"MEME_ROSTER_ORIGIN":"server","MEME_ROSTER_COMMIT":binding,
         "MEME_ROSTER":str(job/"private" if zero else job/"private/roster"),
         "MEME_JOB_EVIDENCE":str(job/"private/mcp-evidence"),
         "MEME_SEED":str(DESIGN["seed"]),"MEME_SIZE":str(design_value(task,"size")),
         "MEME_PAPER_SAMPLE":"1" if DESIGN["paper_sample"] else "0",
         "MEME_ROSTER_SHA256":plan["roster_sha256"]}
    proof=read_admission(env,task)
    digest=env["MEME_SERVER_ROSTER_ADMISSION_SHA256"]
    need(digest==plan.get("server_roster_admission_sha256")==receipt.get("server_roster_admission_sha256")
         and proof["dataset"]==roster["dataset"]==plan.get("dataset")==design_value(task,"dataset"),
         "Server roster admission or input dataset differs")
    return {"roster_origin":"mcp-server","server_roster_admission_sha256":digest}


def verify_full_projection(task, plan, receipt):
    # The trusted task source, not a benchmark profile name, determines
    # whether the evaluator supplied full or ablated evidence.
    path = ("tasks/copy_trading_modeling/evidence_projection.py" if task.endswith("modeling")
            else "tasks/copy_trading_zeroshot/mcp/evidence_projection.py")
    commits = (plan["commit"], plan.get("mcp_source_commit", plan["commit"]))
    pairs = [(r.get("evidence_projection"), r.get("evidence_projection_sha256")) for r in (plan, receipt)]
    if task.endswith("modeling") and pairs == [(None, None)] * 2:
        # Only the original v6 implementation before Modeling masks existed
        # may establish implicit full through both immutable source trees.
        for commit in commits:
            need(not subprocess.check_output(["git", "ls-tree", "-r", commit, "--", path], cwd=ROOT).strip(),
                 "Missing explicit full Modeling evidence projection")
        return {"evidence_projection": "full", "evidence_projection_sha256": None}
    need(all(arm == "full" for arm, _ in pairs), "Q4 requires full, unmasked evidence")
    digest = sha256(source_bytes(commits[1], path)).hexdigest()
    need(sha256(source_bytes(commits[0], path)).hexdigest() == digest
         and pairs == [("full", digest)] * 2, "Full evidence projection receipt/source differs")
    return {"evidence_projection": "full", "evidence_projection_sha256": digest}


def utc_stamp(value):
    need(isinstance(value, str), "Missing actual native job/trial timestamp")
    stamp = datetime.fromisoformat(value)
    # Harbor job records are UTC; older native job stamps omit the offset.
    return stamp.astimezone(timezone.utc) if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc)


def native_execution(job, task, plan, retention, trial_ids):
    """Read actual native resource, trial, image and private state receipts."""
    zero = task.endswith("zeroshot")
    expected = design_value(task,"size") if zero else 1
    native, _ = read(job / "native-job-input.json")
    need(native.get("job_name") == job.name and native.get("n_attempts") == 1
         and native.get("n_concurrent_trials") == 1 and native.get("retry", {}).get("max_retries") == 0,
         "Native job identity/attempt condition differs")
    need(retention.get("exclusive_job_tree") == job.name, "Missing private job workspace identity")
    result, _ = read(job / "result.json")
    start, end = utc_stamp(result.get("started_at")), utc_stamp(result.get("finished_at"))
    need(start <= end and result.get("n_total_trials") == expected and isinstance(result.get("id"), str),
         "Incomplete native job stamp")
    resources, _ = read(job / "resources.json")
    need(resources.get("resource_limits_verified") is True, "Missing actual verified cgroup limits")
    host = resources["host"]
    host_keys = ("architecture", "cpu_model", "available_logical_cpus", "parallel_trials", "swap_total_bytes")
    need(all(host.get(k) is not None and host[k] != "unknown" for k in host_keys)
         and host["parallel_trials"] == 1 and host["swap_total_bytes"] == 0, "Unknown or different host resource condition")
    topology = plan.get("execution_topology", "single-agent-job")
    shared = topology == "two-agents-shared-mcp"
    need(shared and host.get("shared_mcp") is True and host.get("concurrent_agent_ceiling") == 2
         and host.get("mcp_cpu_ceiling_shared") is True,
         "Q4 load evidence requires the tracked shared coordinator (also for a solo lane)")
    # Both queues use the same shared launcher. A separate logical evaluator
    # may reuse its physical container, but never another job's state.
    need(job.parent.name in ("zero", "zero-peer", "modeling") and (job.parent.parent / "status.log").is_file(),
         "Missing actual shared coordinator receipt")
    lane, _ = read(job / "private/mcp-evidence/lane-config.json")
    rel = f"{job.parent.name}/{job.name}/private"
    server_owned=plan.get("roster_origin")=="mcp-server"
    # A fresh server-owned lane is saved before the sampler writes its roster,
    # so its config has an empty initial digest and its roster mount is writable
    # only to the trusted evaluator. The sealed hash is verified separately.
    roster_path=("/jobs/" if server_owned else "/input/jobs/")+rel+("" if zero else "/roster")
    lane_hash=lane.get("MEME_ROSTER_SHA256")
    need((lane_hash in ("",plan["roster_sha256"]) if server_owned else lane_hash==plan["roster_sha256"])
         and lane.get("MEME_MCP_ROSTER_DIR")==roster_path
         and (not server_owned or lane.get("MEME_ROSTER_ORIGIN")=="server"),
         "MCP private lane/roster binding differs")
    need(lane.get("MEME_TASK") == task and lane.get("MEME_PERSISTENT") == ("1" if zero else "0")
         and lane.get("MEME_INPUT_MODE") == "local-release" and lane.get("MEME_SEED") == str(DESIGN["seed"])
         and lane.get("MEME_SIZE") == str(design_value(task,"size")) and lane.get("MEME_PAPER_SAMPLE") == "1"
         and lane.get("MEME_MCP_EVIDENCE_DIR") == f"/jobs/{rel}/mcp-evidence"
         and lane.get("MEME_MCP_QUERY_DIR") == f"/jobs/{rel}/query-files",
         "MCP private lane/roster binding differs")
    pid_path = job / "private/mcp-evidence/server.pid"
    need(pid_path.is_file() and pid_path.read_text().strip().isdigit() and int(pid_path.read_text().strip()) > 1,
         "Missing actual private MCP session receipt")
    if zero:
        rows = resources["trials"]
        need(resources.get("expected_trials") == expected and len(rows) == expected,
             "Missing per-question resource receipts")
    else:
        (trial,) = [p for p in job.glob("*/result.json") if p.parent.name != "private"]
        rows = {trial.parent.name: resources["services"]}
        need((job / "private/agent-work").is_dir(), "Missing independent Modeling work directory")
    seen_trials, main_ids, image_ids, mcp_ids = set(), set(), {"main": set(), "mcp-server": set()}, set()
    for name, services in rows.items():
        need(Path(name).name == name and set(services) == set(image_ids)
             and all(row.get("kernel_cgroup") is not None for row in services.values())
             and verify_resource_limits(services, reviewed_host_swap_total_bytes=host["swap_total_bytes"]),
             "Actual native resources differ")
        trial, _ = read(job / name / "result.json")
        need(trial.get("trial_name") == name and trial.get("config", {}).get("job_id") == result["id"]
             and start <= utc_stamp(trial.get("started_at")) <= utc_stamp(trial.get("finished_at")) <= end,
             "Native trial stamp is not bound to this job")
        seen_trials.add(trial.get("id"))
        for role, row in services.items():
            need(isinstance(row.get("container_id"), str) and re.fullmatch(r"[0-9a-f]{64}", row["container_id"])
                 and isinstance(row.get("image_id"), str) and re.fullmatch(r"sha256:[0-9a-f]{64}", row["image_id"]),
                 "Missing actual container/image identity")
            image_ids[role].add(row["image_id"])
        main_ids.add(services["main"]["container_id"])
        mcp_ids.add(services["mcp-server"]["container_id"])
    need(seen_trials == set(trial_ids) and len(main_ids) == expected and len(mcp_ids) == 1
         and all(len(ids) == 1 for ids in image_ids.values()), "Reused Agent container or mixed native image condition")
    if zero:
        need(all((job / f"private/agent-telemetry/case-{i:03d}/session.jsonl").is_file()
                 for i in range(1, expected+1)), "Missing per-case native session logs")
    else:
        need((job / "private/session.jsonl").is_file(), "Missing fresh Modeling fit/live session log")
    identity = {"agent_image_id": next(iter(image_ids["main"])), "mcp_image_id": next(iter(image_ids["mcp-server"])),
                "resource_condition": {k: host[k] for k in (*host_keys, "shared_mcp", "concurrent_agent_ceiling", "mcp_cpu_ceiling_shared")}}
    actual = {"native_job_id": result["id"], "main_container_ids": sorted(main_ids),
              "mcp_container_id": next(iter(mcp_ids)), "mcp_session_path": lane["MEME_MCP_EVIDENCE_DIR"],
              "mcp_image_id": identity["mcp_image_id"],
              "started_at": start.isoformat(), "finished_at": end.isoformat()}
    return identity, actual


def stopped_peer_coordinator_window(log, lane, label, commit, pstart, observed_end):
    """Bind one actual lane launch/stop, even if the lane ran earlier jobs.

    The same coordinator may have adopted a peer and launched the next
    repetition. The selected launch must be the unique lane launch in
    progress at the native job's start, followed by its own STOP, not a
    later launch or a different job's terminal status.
    """
    events = []
    last = None
    for line in log.read_text().splitlines():
        match = re.fullmatch(rf"(\S+) (LAUNCH|COMPLETE|STOP) {re.escape(lane)} (\S+) (.*)", line)
        if not match:
            need(re.search(rf" (?:LAUNCH|COMPLETE|STOP) {re.escape(lane)}(?: |$)", line) is None,
                 "Stopped peer has malformed coordinator lane event")
            continue
        at = utc_stamp(match[1])
        need(last is None or last <= at, "Stopped peer coordinator lane timestamps differ")
        last = at
        events.append((at, match[2], match[3], match[4]))
    # Each lane can launch only after the previous lane job terminated.
    # An open final launch is allowed (another repetition still running).
    opened = None
    windows = []
    for event in events:
        at, action, profile, detail = event
        if action == "LAUNCH":
            need(opened is None and re.fullmatch(r"source=[0-9a-f]{40}", detail) is not None,
                 "Stopped peer has ambiguous coordinator launch")
            opened = event
        else:
            need(opened is not None and profile == opened[2] and
                 (detail == "exit=0" if action == "COMPLETE"
                  else re.fullmatch(r"exit=[1-9]\d*; preserve native evidence", detail) is not None),
                 "Stopped peer has ambiguous coordinator terminal status")
            windows.append((opened, event))
            opened = None
    candidates = [(launch, stop) for launch, stop in windows
                  if launch[0] <= pstart <= stop[0]]
    need(len(candidates) == 1 and (opened is None or opened[0] > pstart),
         "Stopped peer lacks an exact ordered coordinator launch/stop")
    launch, stop = candidates[0]
    need(launch[2:] == (label, "source=" + commit)
         and stop[1] == "STOP" and pstart <= observed_end <= stop[0],
         "Stopped peer lacks an exact ordered coordinator launch/stop")
    return stop[0]


def cancelled_preagent_successor(other, path, result, plan, profile, ordinal, prior_end, trial_ids):
    """Exactly one adjacent Harbor cancellation in setup, never native load."""
    name = path.parent.name
    trial, digest = read(path)
    start, end = utc_stamp(trial.get("started_at")), utc_stamp(trial.get("finished_at"))
    cfg = trial.get("config", {})
    agent = cfg.get("agent", {})
    setup = trial.get("environment_setup") or {}
    es, ee = utc_stamp(setup.get("started_at")), utc_stamp(setup.get("finished_at"))
    need(re.fullmatch(rf"case-{ordinal:03d}__[A-Za-z0-9]+", name) is not None
         and trial.get("trial_name") == name and cfg.get("job_id") == result["id"]
         and trial.get("id") and trial["id"] not in trial_ids
         and agent.get("model_name") == profile["model"]
         and agent.get("kwargs", {}).get("harness") == profile["harness"]
         and agent.get("kwargs", {}).get("task_instruction_version") == plan["task_instruction_version"]
         and agent.get("kwargs", {}).get("task_instruction_sha256") == plan["task_instruction_sha256"]
         and prior_end <= start <= es <= ee <= end
         and (trial.get("exception_info") or {}).get("exception_type") == "CancelledError"
         and all(k in trial and trial[k] is None for k in
                 ("agent_setup", "agent_execution", "agent_result", "verifier", "verifier_result", "step_results")),
         "Stopped peer successor is not an exactly adjacent pre-Agent cancellation")
    telemetry = other / "private/agent-telemetry" / f"case-{ordinal:03d}"
    required_empty = [telemetry / f for f in ("provider.jsonl", "session.jsonl", "native-tools.jsonl")]
    required_empty += [path.parent / "artifacts/evidence/provider.jsonl",
                       path.parent / "artifacts/agent/native-tools.jsonl"]
    need(all(p.is_file() and p.stat().st_size == 0 for p in required_empty)
         and all(p.stat().st_size == 0 for p in telemetry.rglob("*") if p.is_file())
         and not any(p.is_file() and p.stat().st_size > 0
                     for d in ("agent", "verifier", "artifacts/agent", "artifacts/evidence")
                     for p in (path.parent / d).rglob("*"))
         and not list((other / "private/mcp-evidence/receipts").glob(f"case-{ordinal:03d}*"))
         and not (path.parent / "artifacts/evidence/result.json").exists(),
         "Stopped peer canceled successor contains Agent, model, verifier or durable evidence")
    return end, {"cancelled_preagent_successor": name,
                 "cancelled_preagent_successor_sha256": digest,
                 "cancelled_preagent_successor_finished_at": end.isoformat(),
                 "cancelled_preagent_empty_telemetry_sha256": sha256(b"").hexdigest()}


def stopped_zeroshot_peer(other, result, plan, resources, actual, pstart):
    """Prove observed environmental load, never turn an interrupted job into a scored run.

    A ZeroShot queue can stop before Harbor writes its job finished_at.  Only
    already finished, individually resource-bound native trials and the real
    nonzero coordinator stop establish a lower observation bound.  No guessed
    job end and no partial ledger admission.
    """
    task = "copy_trading_zeroshot"
    config = plan.get("configuration")
    need(other.parent.name in ("zero", "zero-peer")
         and config in DESIGN["conditions"][task]["configurations"]
         and result.get("finished_at") is None
         and (other / "stopped.json").is_file()
         and not (other / "batch-result.json").exists()
         and not (other / "aggregate.json").exists(),
         "Missing actual native stopped-peer evidence")
    stopped, stop_hash = read(other / "stopped.json")
    profile = json.loads(source_bytes(plan["commit"], config))
    need(plan.get("synthetic") is False and plan.get("official_cohort") is True
         and (plan.get("seed"), plan.get("size"), plan.get("paper_sample"))
         == (DESIGN["seed"], design_value(task, "size"), DESIGN["paper_sample"])
         and plan.get("execution_topology") == "two-agents-shared-mcp"
         and plan.get("evaluation_protocol") == design_value(task, "evaluation_protocol")
         and plan.get("requested_model") == profile["model"] == DESIGN["model"]
         and plan.get("reasoning_effort") == profile["reasoning_effort"] == DESIGN["reasoning_effort"]
         and plan.get("harness") == profile["harness"]
         and plan.get("evidence_projection") == "full",
         "Stopped peer profile or condition differs")
    verify_prompt(task, plan)
    host = resources["host"]
    trials = resources["trials"]
    size = plan["size"]
    stats = result["stats"]
    cancelled = stats.get("n_cancelled_trials")
    need(type(cancelled) is int and cancelled in (0, 1)
         and host.get("shared_mcp") is True and host.get("concurrent_agent_ceiling") == 2
         and host.get("mcp_cpu_ceiling_shared") is True and host.get("parallel_trials") == 1
         and host.get("swap_total_bytes") == 0 and resources.get("expected_trials") == size
         and result.get("n_total_trials") == size and 0 < len(trials) < size
         and stats.get("n_completed_trials") == len(trials) + cancelled
         and stats.get("n_errored_trials") == 1 + cancelled
         and stats.get("n_pending_trials") == size - len(trials) - cancelled
         and stats.get("n_running_trials") == stats.get("n_retries") == 0,
         "Stopped peer lacks an exact observed native trial prefix")
    native_paths = {p.parent.name: p for p in other.glob("case-*/result.json")}
    extra = set(native_paths) - set(trials)
    need(set(trials) <= set(native_paths) and len(extra) == cancelled,
         "Stopped peer native resource/trial coverage differs")
    last, trial_ids, main_ids = None, set(), set()
    last_hash = None
    for ordinal, (name, services) in enumerate(sorted(trials.items()), 1):
        need(re.fullmatch(rf"case-{ordinal:03d}__[A-Za-z0-9]+", name) is not None
             and set(services) == {"main", "mcp-server"}
             and all(row.get("kernel_cgroup") is not None for row in services.values())
             and verify_resource_limits(services, reviewed_host_swap_total_bytes=0),
             "Stopped peer native trial order or resources differ")
        main, mcp = services["main"], services["mcp-server"]
        need(re.fullmatch(r"sha256:[0-9a-f]{64}", str(plan.get("agent_image_id"))) is not None
             and main["image_id"] == plan["agent_image_id"]
             and re.fullmatch(r"[0-9a-f]{64}", str(main.get("container_id"))) is not None
             and main["container_id"] not in main_ids
             and mcp["container_id"] == actual["mcp_container_id"]
             and re.fullmatch(r"sha256:[0-9a-f]{64}", str(actual.get("mcp_image_id"))) is not None
             and mcp["image_id"] == actual["mcp_image_id"],
             "Stopped peer image or physical shared MCP differs")
        trial, trial_hash = read(other / name / "result.json")
        start, end = utc_stamp(trial.get("started_at")), utc_stamp(trial.get("finished_at"))
        tc = trial.get("config", {})
        agent = tc.get("agent", {})
        need(trial.get("trial_name") == name and tc.get("job_id") == result["id"]
             and trial.get("id") and trial["id"] not in trial_ids
             and agent.get("model_name") == profile["model"]
             and agent.get("kwargs", {}).get("harness") == profile["harness"]
             and agent.get("kwargs", {}).get("task_instruction_version") == plan["task_instruction_version"]
             and agent.get("kwargs", {}).get("task_instruction_sha256") == plan["task_instruction_sha256"]
             and pstart <= start <= end and (last is None or last <= start),
             "Stopped peer actual native trial stamp differs")
        if ordinal < len(trials):
            need(not trial.get("exception_info")
                 and (trial.get("verifier_result") or {}).get("rewards", {}).get("scored_cases") == 1,
                 "Stopped peer preceding native trial is not sealed")
        else:
            need(stopped.get("trial") == name
                 and (trial.get("exception_info") or {}).get("exception_type") == stopped.get("error")
                 and bool(trial.get("exception_info")) and trial.get("verifier_result") is None,
                 "Stopped peer last native failure differs")
            ev, _ = read(other / name / "artifacts/evidence/result.json")
            need(ev.get("item") == ordinal and ev.get("status") == "unanswered"
                 and ev.get("follow") is None and ev.get("submitted_at") is None
                 and ev.get("metrics") is None
                 and not list((other / "private/mcp-evidence/receipts").glob(f"case-{ordinal:03d}*")),
                 "Stopped peer last native failure is not an unscored attempt")
            verify_full_projection(task, plan, ev)
            last_hash = trial_hash
        trial_ids.add(trial["id"]); main_ids.add(main["container_id"]); last = end
    # The cancelled successor is outside the resource-bound load prefix and
    # cannot extend its observation end. Require an actual adjacent setup
    # cancellation and bind its original native trial and empty-telemetry proof.
    observed_end, cancellation = last, {}
    if cancelled:
        observed_end, cancellation = cancelled_preagent_successor(
            other, native_paths[next(iter(extra))], result, plan, profile,
            len(trials) + 1, last, trial_ids)
    label = Path(config).parent.name
    lane = other.parent.name
    log = other.parent.parent / "status.log"
    need(log.is_file(), "Missing actual stopped peer coordinator status")
    stop_at = stopped_peer_coordinator_window(log, lane, label, plan["commit"], pstart, observed_end)
    return last, {"peer_status": "stopped_observed_load", "finished_at": None,
                  "last_observed_native_trial": stopped["trial"],
                  "last_observed_native_trial_finished_at": last.isoformat(),
                  "coordinator_stopped_at": stop_at.isoformat(),
                  "stopped_receipt_sha256": stop_hash,
                  "last_observed_native_trial_sha256": last_hash,
                  "coordinator_status_sha256": sha256(log.read_bytes()).hexdigest(),
                  **cancellation}


def actual_peer_overlap(job, actual):
    """Use other native job stamps in the same shared coordinator, not a guess."""
    peers = []
    start, end = utc_stamp(actual["started_at"]), utc_stamp(actual["finished_at"])
    root = job.parent.parent
    for lane in ("zero", "zero-peer", "modeling"):
        if lane == job.parent.name:
            continue
        for other in sorted((root / lane).glob("*/")):
            stamp_path = other / "result.json"
            if not stamp_path.is_file():
                need(not (other / "native-job-input.json").is_file(), "Peer native job has unknown timing")
                continue
            result, _ = read(stamp_path)
            pstart = utc_stamp(result.get("started_at"))
            if pstart >= end:
                continue
            plan, _ = read(other / "batch-plan.json")
            resources, _ = read(other / "resources.json")
            stopped_proof = {}
            if result.get("finished_at") is None:
                pend, stopped_proof = stopped_zeroshot_peer(other, result, plan, resources, actual, pstart)
            else:
                need(not (other / "stopped.json").exists(),
                     "Stopped peer cannot have a fabricated native finished_at")
                pend = utc_stamp(result.get("finished_at"))
            need(pend >= pstart, "Peer native job timestamps differ")
            overlap_start, overlap_end = max(start, pstart), min(end, pend)
            if overlap_start >= overlap_end:
                continue
            services = resources.get("trials", {}).values() if "trials" in resources else [resources["services"]]
            need(any(row["mcp-server"]["container_id"] == actual["mcp_container_id"] for row in services),
                 "Peer load does not bind to the actual shared MCP")
            profile_hash = sha256(source_bytes(plan["commit"], plan["configuration"])).hexdigest()
            need(isinstance(plan.get("evaluation_protocol"), str) and isinstance(plan.get("evidence_projection"), str),
                 "Peer actual protocol/evidence treatment is unknown")
            peers.append({"job": other.name, "configuration": plan["configuration"],
                          "profile_sha256": profile_hash, "evaluation_protocol": plan["evaluation_protocol"],
                          "evidence_projection": plan["evidence_projection"],
                          **({"provider_block_policy":plan["provider_block_policy"]} if "provider_block_policy" in plan else {}),
                          "started_at": pstart.isoformat(), "finished_at": pend.isoformat(),
                          "overlap_start": overlap_start.isoformat(), "overlap_end": overlap_end.isoformat(),
                          **stopped_proof})
    return sorted(peers, key=lambda p: (p["overlap_start"], p["job"]))


def public_peer_overlap(peers):
    """Retain proof digests and real stamps, not private native trial suffixes."""
    public = []
    for peer in peers:
        row = dict(peer)
        for field in ("last_observed_native_trial", "cancelled_preagent_successor"):
            if field in row:
                match = re.fullmatch(r"case-(\d{3})__[A-Za-z0-9]+", row.pop(field))
                need(match is not None, "Invalid private native trial name")
                row[field + "_ordinal"] = int(match[1])
        public.append(row)
    return public


def verify_peer_policy(peers, policy):
    need(isinstance(policy, dict), "Missing predeclared Q4 peer load policy")
    mode = policy.get("mode")
    need(mode in ("solo", "paired"), "Predeclare solo or paired Q4 peer load")
    if mode == "solo":
        need(not peers, "Unexpected benchmark peer load")
    else:
        keys = ("configuration", "profile_sha256", "evaluation_protocol", "evidence_projection")
        need(all(isinstance(policy.get(k), str) and policy[k] for k in keys) and peers
             and all(all(p[k] == policy[k] for k in keys) and p.get("provider_block_policy")==policy.get("provider_block_policy") for p in peers),
             "Actual peers do not match the predeclared load condition")


def verify_frozen_identities(runs, condition, frozen_keys):
    first = runs[0]["identity"]
    need(all(first[k] == condition[k] for k in frozen_keys), "Run differs from the prelaunch freeze")
    keys = set(first) - {"commit", "mcp_source_commit", "mcp_image_source_commit", "roster_sha256",
                         "server_roster_admission_sha256"}
    need(all(all(r["identity"][k] == first[k] for k in keys) and r["cases"] == runs[0]["cases"] for r in runs),
         "Repetitions differ in source/profile/prompt/roster/model/condition")


def verify_modeling_roster_condition(plan, receipt, roster):
    task="copy_trading_modeling"
    size=design_value(task,"size")
    need(roster["ordered_identity_sha256"]==plan["ordered_identity_sha256"]==design_value(task,"ordered_identity_sha256")
         and roster["cutoff"]==plan["cutoff"]==receipt["cutoff"]==design_value(task,"cutoff")
         and (roster["seed"],roster["size"],roster["paper_sample"])==(DESIGN["seed"],size,DESIGN["paper_sample"])
         and roster["fit_seconds"]==plan["fit_seconds"]==design_value(task,"fit_seconds")
         and roster["shared_live_seconds"]==plan["shared_live_seconds"]==design_value(task,"shared_live_seconds"),
         "Modeling cutoff/roster mismatch")


def verify_modeling_history(job, plan, receipt, roster):
    """Keep only dynamic-as-of runs; check the actual per-signal history receipts."""
    task = "copy_trading_modeling"
    policy = DESIGN["conditions"][task]["history_policy"]
    need(plan.get("history_policy") == receipt.get("history_policy") == policy,
         "Retired fixed-cutoff or different Modeling history condition")
    pagination = DESIGN["conditions"][task]["history_pagination_policy"]
    need(plan.get("history_pagination_policy") == receipt.get("history_pagination_policy") == pagination,
         "Modeling history pagination differs from the frozen v6 condition")
    cases = roster["cases"]
    raw = (job / "private/mcp-evidence/accepted-times.jsonl").read_text()
    timings = [json.loads(line) for line in raw.splitlines()]
    need(len(timings) == len(cases) == design_value(task,"size"), "Incomplete dynamic history receipts")
    for actual, case in zip(timings, cases, strict=True):
        need((actual["ordinal"], actual["history_cutoff"], actual["history_before_block"]) ==
             (case["ordinal"], case["signal_time"], case["signal_block"]),
             "Progressive history boundary differs from its issued signal")
    need((receipt["history_final_cutoff"], receipt["history_final_before_block"]) ==
         (cases[-1]["signal_time"], cases[-1]["signal_block"]),
         "Final Modeling history boundary differs from the issued roster")
    progress, _ = read(job / "private/mcp-evidence/progress.json")
    fit = receipt["fit_elapsed_ns"]; live = receipt["live_elapsed_ns"]
    condition=DESIGN["conditions"][task]
    need(receipt["fit_limit_seconds"]==condition["fit_seconds"]
         and receipt["shared_live_limit_seconds"]==condition["shared_live_seconds"],
         "Incorrect Modeling fit/live time budget")
    fit_limit, live_limit = receipt["fit_limit_seconds"] * 10**9, receipt["shared_live_limit_seconds"] * 10**9
    need(progress["phase"] == "complete" and progress["submitted"] == design_value(task,"size")
         and progress["fit_transition"] == receipt["fit_transition"] in ("sealed", "fit_deadline")
         and 0 <= fit <= fit_limit and (receipt["fit_transition"] != "fit_deadline" or fit == fit_limit)
         and 0 <= live <= live_limit and progress["live_start_ns"] - progress["fit_start_ns"] == fit
         and progress["live_deadline_ns"] - progress["live_start_ns"] == live_limit
         and timings[-1]["durable_ns"] - progress["live_start_ns"] == live,
         "Missing or inconsistent independent native fit/live clock receipt")
    mcp_commit = plan.get("mcp_source_commit", plan["commit"])
    # If this task joined a previously deployed shared image, retain the
    # actual base and exact service overlay evidence; do not label it a full
    # rebuild or assume equivalent source for a later repetition.
    image_commit = plan.get("mcp_image_source_commit", mcp_commit)
    service_sha = plan.get("mcp_service_source_sha256")
    if "mcp_image_source_commit" in plan:
        lane, _ = read(job / "private/mcp-evidence/lane-config.json")
        need(service_sha is not None and lane.get("MEME_MCP_SERVICE_SOURCE_SHA256") == service_sha
             and lane.get("MEME_MCP_SERVICE_SOURCE_COMMIT") == mcp_commit,
             "Modeling service overlay source receipt mismatch")
    return {"history_policy":policy, "history_pagination_policy":pagination, "mcp_image_source_commit":image_commit,
            "mcp_image_source_sha256":source_signature(image_commit, plan["configuration"]),
            "mcp_service_source_sha256":service_sha}


def freeze_identity(job, task, config):
    plan, _ = read(job / "batch-plan.json")
    b, batch_hash = read(job / "batch-result.json")
    need(plan.get("provider_block_policy")==design_value(task,"provider_block_policy"),
         "Prospective provider-block outcome policy is not the predeclared Q4 condition")
    size=design_value(task,"size")
    need(plan.get("configuration") == config, f"{job.name}: profile mismatch")
    need(plan["synthetic"] is False and (plan["seed"],plan["size"],plan["paper_sample"])
         == (DESIGN["seed"],size,DESIGN["paper_sample"]), "Wrong real cohort")
    need(plan["evaluation_protocol"] == design_value(task, "evaluation_protocol")
         and plan["task_instruction_version"] == design_value(task, "task_instruction_version"), "Protocol or prompt mismatch")
    verify_prompt(task, plan)
    retention, _ = read(job / "private/retention.json")
    need(retention.get("schema") == "memebench-run-retention-v1"
         and retention.get("session_log_pattern") == DESIGN["conditions"][task]["session_log_pattern"],
         "Missing the final native session logging condition")
    profile = json.loads(source_bytes(plan["commit"], config))
    need(profile["model"] == DESIGN["model"] and profile["reasoning_effort"] == DESIGN["reasoning_effort"],
         "Model/effort differs from the Q4 design")
    mcp_commit = plan.get("mcp_source_commit", plan["commit"])
    condition=DESIGN["conditions"][task]
    mcp_minimum=condition.get("minimum_mcp_source_commit",design_value(task,"minimum_execution_source_commit"))
    need(isinstance(mcp_minimum,str) and len(mcp_minimum)==40,"Q4 MCP source is not yet qualified")
    need(subprocess.run(["git", "merge-base", "--is-ancestor", mcp_minimum, mcp_commit],
                        cwd=ROOT, check=False).returncode == 0,
         "MCP evaluator source predates the qualified task condition")
    profile_hash = sha256(source_bytes(plan["commit"], config)).hexdigest()
    common = {"commit": plan["commit"], "mcp_source_commit": mcp_commit,
              "source_sha256": source_signature(plan["commit"], config),
              "mcp_source_sha256": source_signature(mcp_commit, config),
              "profile_sha256":profile_hash, "configuration":config,
              "task_instruction_sha256": plan["task_instruction_sha256"],
              "task_instruction_version": plan["task_instruction_version"],
              "evaluation_protocol":plan["evaluation_protocol"],
              "roster_sha256":plan["roster_sha256"],
              "execution_topology":plan.get("execution_topology","single-agent-job"),
              "network_policy":plan.get("network_policy")}
    usage = b.get("provider_usage",{})
    if task=="copy_trading_zeroshot":
        need(b["synthetic"] is False and b["scored_cases"]==size
             and b["official_cohort"] is True, "Incomplete or nonofficial ZeroShot receipt")
        agg, _ = read(job/"aggregate.json"); system=agg["system"]
        common.update(verify_signal_metadata(task,plan,b))
        need(all(system.get(k)==common[k] for k in ("signal_identity_policy","signal_metadata_proof_sha256")),
             "ZeroShot published system proof identity disagrees with native receipt")
        need(agg["code_commit"]==plan["commit"] and agg["configuration"]["sha256"]==profile_hash
             and agg["dataset"]==design_value(task,"dataset") and agg["metrics"]==b["metrics"], "Aggregate provenance mismatch")
        need(system["harness"]==profile["harness"] and system["requested_model"]==profile["model"]
             and system["reasoning_effort"]==profile["reasoning_effort"]
             and system["auth_mode"]==DESIGN["auth_mode"], "Harness/provider mismatch")
        common.update(verify_full_projection(task, plan, b))
        need(not b.get("resumed") and not b.get("invalidated_infrastructure_attempts"),
             "Repeatability requires fresh repetitions; preserve a recovered run separately")
        roster, roster_hash=read(job/"private/roster.json")
        common.update(verify_server_roster(task,job,plan,b,roster))
        need(common.get("server_roster_admission_sha256")==system.get("server_roster_admission_sha256"),
             "ZeroShot published server admission differs from native receipt")
        ledger, ledger_hash=read(job/"private/decisions.json")
        need(ledger_hash==b["ledger_sha256"] and roster_hash==plan["roster_sha256"],"Private receipt hash mismatch")
        ordered=roster["queue_sha256"]
        need(ordered==plan["queue_sha256"]==COHORTS[size][1],"Different ZeroShot roster")
        trials=[case["trial_id"] for case in b["cases"]]
        returned=system["returned_model"]; metrics=b["metrics"]
        cases=roster["cases"]
        for index,(case,row) in enumerate(zip(cases,ledger,strict=True),1):
            need(case["item"]==row["item"]==index and case["sample_id"]==row["sample_id"],
                 "ZeroShot ledger does not match issued case")
            need(row["status"] in ("answered","timeout","no_answer") and type(row["follow"]) is bool
                 and (row["status"]=="answered" or not row["follow"]), "Invalid ZeroShot status")
    else:
        need(b["plan"]==plan and b["resource_limits_verified"] is True,"Modeling receipt disagrees with plan")
        rec=b["receipt"]
        common.update(verify_signal_metadata(task,plan,rec))
        common.update(verify_full_projection(task, plan, rec))
        need(not rec["synthetic"] and rec["decisions"]==size
             and rec["fit_limit_seconds"]==design_value(task,"fit_seconds")
             and rec["shared_live_limit_seconds"]==design_value(task,"shared_live_seconds"),
             "Incomplete or wrong Modeling fit/live receipt")
        need(b["provider_identity"]["requested_model"]==profile["model"]
             and b["provider_identity"]["transport"]=="native-direct", "Modeling native provider mismatch")
        roster,roster_hash=read(job/"private/roster/roster.json")
        common.update(verify_server_roster(task,job,plan,rec,roster))
        need(roster_hash==plan["roster_sha256"]==rec["roster_sha256"],"Modeling roster hash mismatch")
        ledger_path=job/"private/mcp-evidence/ledger/decisions.jsonl"
        raw=ledger_path.read_bytes();ledger_hash=sha256(raw).hexdigest()
        ledger=[json.loads(line) for line in raw.splitlines()]
        cases=roster["cases"]
        ordered=roster["ordered_identity_sha256"]
        verify_modeling_roster_condition(plan,rec,roster)
        common["cutoff"]=rec["cutoff"]
        common.update(verify_modeling_history(job, plan, rec, roster))
        trials=[b["trial_id"]]
        returned=b["provider_identity"]["returned_model"];metrics=rec["metrics"]
        for index,(case,row) in enumerate(zip(cases,ledger,strict=True),1):
            need(case["ordinal"]==row["ordinal"]==index and sha256(bytes.fromhex(row["sample_id"])).hexdigest()==case["opaque_id_sha256"]
                 and type(row["follow"]) is bool, "Modeling ledger does not match issued case")
            row["status"]="answered"
    expected_dataset=design_value(task,"dataset")
    need(roster["dataset"]==expected_dataset and len(cases)==len(ledger)==size,
         "Wrong task dataset or incomplete ledger")
    common["dataset"]=expected_dataset
    need(len(set(trials))==len(trials) and len(trials)==(size if task.endswith("zeroshot") else 1),
         "Missing independent native trial identities")
    need(returned is None and profile["harness"]=="codex-sdk"
         and usage.get("requested_models")==[profile["model"]] and usage.get("native_turns_completed",0)>0
         or isinstance(returned,str) and (returned==profile["model"] or returned.startswith(profile["model"]+"-20")),
         "Missing exact native model evidence")
    common.update(ordered_identity_sha256=ordered, returned_model=returned, seed=DESIGN["seed"], size=size, paper_sample=DESIGN["paper_sample"])
    resource_identity, actual = native_execution(job, task, plan, retention, trials)
    common.update(resource_identity)
    return {"identity":common, "actual_execution":actual, "job":job.name,"trials":trials,"ledger":ledger,"cases":cases,
            "batch_sha256":batch_hash,"ledger_sha256":ledger_hash,"metrics":metrics,
            "usage":usage}


def paired(a,b,answered_only=False):
    pairs=[(x,y) for x,y in zip(a,b,strict=True)
           if not answered_only or x["status"]==y["status"]=="answered"]
    flips=[(x["follow"],y["follow"]) for x,y in pairs]
    n=len(flips);same=sum(x==y for x,y in flips)
    both=sum(x and y for x,y in flips);either=sum(x or y for x,y in flips)
    return {"n":n,"agreement":same,"agreement_rate_pct":100*same/n if n else None,
            "follow_to_skip":sum(x and not y for x,y in flips),"skip_to_follow":sum(not x and y for x,y in flips),
            "both_follow":both,"either_follow":either,"follow_intersection_over_union":both/either if either else None}


def statistics(values):
    valid=[v for v in values if v is not None]
    return {"values":values,"valid_repetitions":len(valid),
            "min":min(valid) if valid else None,"max":max(valid) if valid else None,
            "population_std":pstdev(valid) if valid else None}


def analyze(ledgers, rows):
    """Score the exact same ordered replay rows, never a new model or strategy."""
    need(len(ledgers)==3 and len(rows)>0 and all(len(l)==len(rows) for l in ledgers),"Three complete matched repetitions required")
    ids=[r["sample_id"].hex() for r in rows]
    need(len(set(ids))==len(ids),"Duplicate replay identity")
    for ledger in ledgers:
        need([r["sample_id"] for r in ledger]==ids and all(type(r["follow"]) is bool
             and r["status"] in ("answered","timeout","no_answer")
             and (r["status"]=="answered" or not r["follow"]) for r in ledger),"Invalid matched decisions")
    baseline,_=replay_metrics((sid,True,row) for sid,row in zip(ids,rows,strict=True))
    metrics=[]
    for ledger in ledgers:
        m,_=replay_metrics((sid,d["follow"],row) for sid,d,row in zip(ids,ledger,rows,strict=True))
        m["follow_rate_pct"]=100*m["followed_cases"]/len(rows)
        metrics.append(m)
    triples=list(zip(*ledgers,strict=True))
    all_answered=[t for t in triples if all(x["status"]=="answered" for x in t)]
    def agreement(triples):
        n=len(triples);same=sum(len({r["follow"] for r in t})==1 for t in triples)
        return {"n":n,"agreement":same,"agreement_rate_pct":100*same/n if n else None}
    return {"three_way_scored_action":agreement(triples),"three_way_answered_only":agreement(all_answered),
            "pairs":{f"R{i+1}-R{j+1}":{"scored_action":paired(ledgers[i],ledgers[j]),
                     "answered_only":paired(ledgers[i],ledgers[j],True)} for i,j in combinations(range(3),2)},
            "all_follow_baseline":baseline,"repetitions":[{**m,
                "pnl_delta_vs_all_follow_usd":m["realized_pnl_usd"]-baseline["realized_pnl_usd"],
                "roi_delta_vs_all_follow_pp":m["return_pct"]-baseline["return_pct"] if m["return_pct"] is not None and baseline["return_pct"] is not None else None,
                "status_counts":{s:sum(x["status"]==s for x in ledger) for s in ("answered","timeout","no_answer")}}
                for m,ledger in zip(metrics,ledgers,strict=True)],
            "variation":{k:statistics([m[k] for m in metrics]) for k in
                         ("followed_cases","follow_rate_pct","gross_buy_usd","realized_pnl_usd","return_pct")}},triples


def verify_all_follow_reference(task, actual):
    expected=DESIGN["conditions"][task].get("all_follow_reference")
    if expected is not None:
        need(all(k in actual and isinstance(actual[k],(int,float)) and
                 math.isclose(actual[k],value,rel_tol=1e-9,abs_tol=1e-9)
                 for k,value in expected.items()), "Canonical all-follow replay differs from the verified task cohort")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--task",choices=DESIGN["conditions"],required=True)
    p.add_argument("--harness",choices=["simple-agent","pi-agent-session","codex-sdk"],required=True)
    p.add_argument("--shared",type=Path,required=True);p.add_argument("--examples",type=Path,required=True)
    p.add_argument("--condition-record",type=Path,required=True,help="Private prelaunch freeze and repetition attestations")
    p.add_argument("--jobs",nargs=3,type=Path,required=True)
    p.add_argument("--output",type=Path,required=True);p.add_argument("--case-output",type=Path,help="Optional private per-question agreement")
    a=p.parse_args()
    config=next(c for c in DESIGN["conditions"][a.task]["configurations"] if f"/{a.harness}+" in c)
    condition,_=read(a.condition_record)
    need(condition["configuration"]==config and len(condition["repetitions"])==3,"Missing predeclared repetition condition")
    runs=[freeze_identity(j.resolve(),a.task,config) for j in a.jobs]
    frozen_keys=("seed","size","paper_sample","profile_sha256","source_sha256","mcp_source_sha256","task_instruction_sha256",
                 "ordered_identity_sha256","execution_topology","network_policy",
                 "signal_identity_policy","signal_metadata_proof_sha256","evidence_projection",
                 "evidence_projection_sha256","agent_image_id","mcp_image_id","resource_condition",
                 "dataset","roster_origin")
    if a.task == "copy_trading_modeling":
        frozen_keys += ("history_policy","history_pagination_policy","mcp_image_source_sha256","mcp_service_source_sha256")
    verify_frozen_identities(runs, condition, frozen_keys)
    actuals=[r["actual_execution"] for r in runs]
    mains=[cid for a in actuals for cid in a["main_container_ids"]]
    need(len(mains)==len(set(mains)) and len({a["native_job_id"] for a in actuals})==3
         and len({(a["mcp_container_id"],a["mcp_session_path"]) for a in actuals})==3,
         "Native Agent container/job or logical MCP state reused across repetitions")
    trials=[t for r in runs for t in r["trials"]]
    need(len(set(trials))==len(trials) and len({r["job"] for r in runs})==3,"Repeated native job/trial reused")
    for i,(r,record) in enumerate(zip(runs,condition["repetitions"],strict=True),1):
        need(record["repetition"]==i and record["job"]==r["job"] and record["fresh_context"] is True
             and record["fresh_mcp_and_workspace"] is True and isinstance(record["peer_overlap"],list),
             "Missing actual independent run/peer record")
        need(not record.get("reused_core_run") or i==1,"Only first exact core run may be reused")
        peers=actual_peer_overlap(a.jobs[i-1].resolve(), r["actual_execution"])
        need(record["peer_overlap"]==peers, "Declared peer overlap differs from actual native job stamps")
        verify_peer_policy(peers, condition["peer_load_policy"])
    verify_task_mount(a.task,a.shared,a.examples)
    import pyarrow.parquet as pq
    locations=defaultdict(list);rows=[None]*design_value(a.task,"size")
    for i,c in enumerate(runs[0]["cases"]):locations[c["row_group"]].append((i,c["offset"]))
    with pq.ParquetFile(a.examples/TASK_FILENAME) as f:
        for group,entries in locations.items():
            table=f.read_row_group(group,columns=list(FIELDS))
            for (i,_),row in zip(entries,table.take([o for i,o in entries]).to_pylist(),strict=True):rows[i]=row
    summary,triples=analyze([r["ledger"] for r in runs],rows)
    verify_all_follow_reference(a.task,summary["all_follow_baseline"])
    for r,metrics in zip(runs,summary["repetitions"],strict=True):
        for k in ("scored_cases","followed_cases","gross_buy_usd","realized_pnl_usd","return_pct"):
            expected=r["metrics"][k];actual=metrics[k]
            need(actual==expected or actual is not None and expected is not None and math.isclose(actual,expected,rel_tol=1e-9,abs_tol=1e-9),
                 "Canonical replay disagrees with native verified result")
    public_condition={k:condition[k] for k in ("configuration","peer_load_policy",*frozen_keys)}
    public_condition["repetitions"]=[{k:r.get(k) for k in ("repetition","job","fresh_context","fresh_mcp_and_workspace","reused_core_run")}
                                   | {"peer_overlap":public_peer_overlap(r["peer_overlap"])}
                                   for r in condition["repetitions"]]
    public={"experiment":"Q4-repeatability","task":a.task,"harness":a.harness,"model":DESIGN["model"],
            "scope":"three independent repetitions, not a model ranking","condition":public_condition,
            "receipt_hashes":[{k:r[k] for k in ("job","batch_sha256","ledger_sha256","usage")} | {"identity":r["identity"]} for r in runs],
            **summary}
    a.output.write_text(json.dumps(public,indent=2,allow_nan=False)+"\n")
    if a.case_output is not None:
        a.case_output.write_text(json.dumps([{"ordinal":i,"actions":[r["follow"] for r in t],"status":[r["status"] for r in t],
                "all_agree":len({r["follow"] for r in t})==1} for i,t in enumerate(triples,1)],indent=2)+"\n")


if __name__=="__main__":
    main()
