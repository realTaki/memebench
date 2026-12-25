"""Record actual resource ceilings from the local Docker runtime."""
import json
import os
from pathlib import Path
import platform
import subprocess
import time

GIB = 1024**3
LIMITS = {"main": (1, 6 * GIB), "mcp-server": (2, 8 * GIB)}


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True, stderr=subprocess.DEVNULL).strip()


def host_swap_total_bytes():
    try:
        return int(next(x.split()[1] for x in Path("/proc/meminfo").read_text().splitlines()
                        if x.startswith("SwapTotal:")))*1024
    except (OSError,ValueError,StopIteration,IndexError):
        return None


def host_profile():
    try:
        fields = json.loads(subprocess.check_output(["lscpu", "-J"], text=True))["lscpu"]
        model = next(r["data"] for r in fields if r["field"] == "Model name:")
    except (OSError, ValueError, KeyError, StopIteration, subprocess.CalledProcessError):
        model = platform.processor() or "unknown"
    return {"architecture": platform.machine(), "cpu_model": model,
            "available_logical_cpus": len(os.sched_getaffinity(0)),
            "parallel_trials": 1, "swap_total_bytes": host_swap_total_bytes()}


def cgroup_limits(pid):
    """Read kernel-enforced ceilings without starting a process in either container."""
    try:
        rel = next(line.split(":", 2)[2] for line in Path(f"/proc/{pid}/cgroup").read_text().splitlines()
                   if line.startswith("0::"))
        root = Path("/sys/fs/cgroup") / rel.lstrip("/")
        quota, period = (root / "cpu.max").read_text().split()
        ram = (root / "memory.max").read_text().strip()
        swap = (root / "memory.swap.max").read_text().strip()
        return {"cpus": None if quota == "max" else int(quota) / int(period),
                "memory_bytes": None if ram == "max" else int(ram),
                "swap_bytes": None if swap == "max" else int(swap),
                "host_swap_total_bytes": host_swap_total_bytes()}
    except (OSError, ValueError, StopIteration):
        return None


def observe(trial):
    # Harbor v0.15 names the Compose project after its trial directory.
    ids = docker("ps", "-q", "--filter", f"label=com.docker.compose.project={trial.name.lower()}").splitlines()
    persistent=os.environ.get("MEME_MCP_CONTAINER")
    if persistent:
        try: ids += [docker("inspect","--format","{{.Id}}",persistent)]
        except subprocess.CalledProcessError:return None
    if len(ids) != 2:
        return None
    fields = ('{{if index .Config.Labels "com.docker.compose.service"}}{{index .Config.Labels "com.docker.compose.service"}}{{else}}mcp-server{{end}} {{.Id}} '
              '{{.HostConfig.NanoCpus}} {{.HostConfig.CpuQuota}} {{.HostConfig.CpuPeriod}} '
              '{{.HostConfig.Memory}} {{.HostConfig.MemorySwap}} {{.State.Pid}} {{.Image}}')
    services = {}
    for line in docker("inspect", "--format", fields, *ids).splitlines():
        service, container_id, *nums, image_id = line.split()
        nano, quota, period, memory, memory_swap, pid = map(int, nums)
        cpus = nano / 1e9 if nano else quota / period if quota > 0 and period > 0 else None
        services[service] = {"image_id": image_id,"container_id":container_id,"pid":pid, "cpus": cpus, "memory_bytes": memory,
                             "memory_and_swap_bytes": memory_swap, "kernel_cgroup": cgroup_limits(pid)}
    return services if set(services) == set(LIMITS) else None


def verified(services, *, reviewed_host_swap_total_bytes=None):
    for name, (cpus, memory) in LIMITS.items():
        row = services[name]
        if (row["cpus"], row["memory_bytes"], row["memory_and_swap_bytes"]) != (cpus, memory, memory):
            return False
        kernel = row["kernel_cgroup"]
        if kernel is not None:
            if (kernel["cpus"],kernel["memory_bytes"])!=(cpus,memory) or "swap_bytes" not in kernel:
                return False
            # A raw kernel max remains null. Effective available swap is
            # zero only when the host independently attests no swap exists.
            host_swap=kernel.get("host_swap_total_bytes",reviewed_host_swap_total_bytes)
            if kernel["swap_bytes"]!=0 and not (kernel["swap_bytes"] is None and host_swap==0):
                return False
    return True


# Explicit hard account/permission denials cannot become a transient success
# merely because other independently issued provider turns completed.
HARD_RATE_DENIALS = {"insufficient_quota", "invalid_api_key", "authentication_error", "permission_denied",
    "usage_not_included", "billing_hard_limit_reached", "organization_quota_exceeded", "account_deactivated",
    "subscription_sharing_usage_limit_exceeded", "subscription_sharing_workplace_individual_usage_limit_exceeded",
    "GoUsageLimitError", "FreeUsageLimitError"}


def trial_failure(row, entries, requested, decision=None):
    """Stop on unresolved provider/Agent failures, not recovered HTTP history."""
    error=(row.get("exception_info") or {}).get("exception_type")
    rejections=[(i,r) for i,r in enumerate(entries) if r.get("event")=="http" and r.get("status") in (401,403,429)]
    rejected=[r["status"] for _,r in rejections]
    models={r.get("model") for r in entries if r.get("event") in ("response.completed","response.done","response.incomplete")}
    wrong=any(not isinstance(m,str) or not (m==requested or m.startswith(requested+"-20")) for m in models)
    # A successful final Agent result and trusted scored submission are the
    # authoritative completion boundary; HTTP429 from a recovered turn remains
    # in telemetry but is not a terminal failure. Require a completed native
    # response tied to an HTTP200 request after the last rejected attempt.
    sealed=(not error and not wrong and isinstance(decision,dict) and decision.get("synthetic") is False
            and decision.get("status")=="submitted" and type(decision.get("follow")) is bool
            and bool(decision.get("submitted_at"))
            and ((row.get("verifier_result") or {}).get("rewards") or {}).get("scored_cases")==1)
    if sealed and rejected and set(rejected)=={429}:
        hard=any(r.get("error_code") in HARD_RATE_DENIALS or r.get("error_type") in HARD_RATE_DENIALS
                 or ("usage_limit_reached" in (r.get("error_code"),r.get("error_type"))
                     and not (r.get("retry_after") or r.get("error_reset"))) for _,r in rejections)
        subsequent=entries[rejections[-1][0]+1:]
        accepted=set()
        recovered=False
        for r in subsequent:
            request=r.get("request")
            if not isinstance(request,str) or not request:continue
            if r.get("event")=="http" and r.get("status")==200:accepted.add(request)
            elif r.get("event") in ("response.completed","response.done") and r.get("status")=="completed" and request in accepted:
                recovered=True
        if recovered and not hard:rejected=[]
    if (error and error!="AgentTimeoutError") or rejected or wrong:
        return {"error":error,"provider_status":rejected,"model_mismatch":wrong}
    return None


def run_observed(cmd, env, cwd, job, *, expected_trials=1):
    host = host_profile()
    if env.get("MEME_MCP_LANE"):
        host.update(shared_mcp=True, concurrent_agent_ceiling=2, mcp_cpu_ceiling_shared=True)
    receipts = {}
    previous=os.environ.get("MEME_MCP_CONTAINER")
    if env.get("MEME_MCP_CONTAINER"):
        os.environ["MEME_MCP_CONTAINER"]=env["MEME_MCP_CONTAINER"]
    checked=set()
    stopped=None
    with subprocess.Popen(cmd, env=env, cwd=cwd) as process:
        while process.poll() is None:
            for directory in job.glob("*__*"):
                if not directory.is_dir() or directory.name in receipts:
                    continue
                # A recovering MCP may have a new PID after pre-Agent
                # startup. Measure the actual activated trial, not its stale
                # predecessor before the bounded recovery finishes.
                if env.get("MEME_MCP_CONTAINER") and env.get("MEME_TASK_MODE")!="copy_trading_modeling":
                    try:active=json.loads((Path(env["MEME_JOB_EVIDENCE"])/"active.json").read_text())
                    except (OSError,ValueError):continue
                    if active.get("trial")!=directory.name:continue
                try:
                    observed = observe(directory)
                except subprocess.CalledProcessError:
                    continue  # a service may be starting or stopping
                if observed is not None:
                    receipts[directory.name] = observed
                    (directory / "resources.json").write_text(json.dumps(observed, indent=2) + "\n")
            if env.get("MEME_AUTH_FILE") and env.get("MEME_MCP_CONTAINER") and env.get("MEME_TASK_MODE")!="copy_trading_modeling":
                for directory in job.glob("*__*"):
                    result=directory/"result.json"
                    if directory.name in checked or not result.is_file():continue
                    try: row=json.loads(result.read_text())
                    except (OSError,ValueError):continue
                    checked.add(directory.name)
                    meter=directory/"artifacts/evidence/provider.jsonl"
                    entries=[json.loads(line) for line in meter.read_text().splitlines()] if meter.is_file() else []
                    decision=None
                    if any(r.get("event")=="http" and r.get("status")==429 for r in entries):
                        try:decision=json.loads((directory/"artifacts/evidence/result.json").read_text())
                        except (OSError,ValueError):pass
                    failure=trial_failure(row,entries,env.get("MEME_REQUESTED_MODEL","gpt-6-luna"),decision)
                    if failure:
                        stopped={"trial":directory.name,**failure}
                        (job/"stopped.json").write_text(json.dumps(stopped))
                        # Detached queues can inherit SIGINT ignored; terminate
                        # the exact native scheduler. Do not continue dispatching
                        # inactive MCP trials after the first unresolved failure.
                        process.terminate()
                        break
                if stopped:break
            time.sleep(.4)
        if stopped:
            try:status=process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                process.kill()
                status=process.wait()
            for directory in job.glob("*__*"):
                if not directory.is_dir():continue
                ids=docker("ps","-aq","--filter",f"label=com.docker.compose.project={directory.name.lower()}").splitlines()
                if ids:subprocess.run(["docker","rm","-f",*ids],check=False,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        else:
            status = process.wait()
    if previous is None:
        os.environ.pop("MEME_MCP_CONTAINER",None)
    else:
        os.environ["MEME_MCP_CONTAINER"]=previous
    ok = len(receipts) == expected_trials and all(verified(s) for s in receipts.values())
    profile = {"host": host, "resource_limits_verified": ok}
    if expected_trials == 1 and len(receipts) == 1:
        profile["services"] = next(iter(receipts.values()))
    else:
        profile.update(expected_trials=expected_trials, trials=receipts)
    job.mkdir(parents=True, exist_ok=True)
    receipt = job / "resources.json"
    receipt.write_text(json.dumps(profile, indent=2) + "\n")
    if stopped:
        raise SystemExit(f"Stopped at first real inference failure: {job / 'stopped.json'}")
    if status:
        raise subprocess.CalledProcessError(status, cmd)
    if not ok:
        raise SystemExit(f"Container resource ceilings not verified: {receipt}")
