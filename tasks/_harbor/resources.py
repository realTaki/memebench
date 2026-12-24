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


def host_profile():
    try:
        fields = json.loads(subprocess.check_output(["lscpu", "-J"], text=True))["lscpu"]
        model = next(r["data"] for r in fields if r["field"] == "Model name:")
    except (OSError, ValueError, KeyError, StopIteration, subprocess.CalledProcessError):
        model = platform.processor() or "unknown"
    return {"architecture": platform.machine(), "cpu_model": model,
            "available_logical_cpus": len(os.sched_getaffinity(0)),
            "parallel_trials": 1}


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
                "swap_bytes": None if swap == "max" else int(swap)}
    except (OSError, ValueError, StopIteration):
        return None


def observe(job):
    # Harbor v0.15 names the Compose project after its trial directory.
    trials = list(job.glob("harbor__*"))
    if len(trials) != 1:
        return None
    ids = docker("ps", "-q", "--filter", f"label=com.docker.compose.project={trials[0].name.lower()}").splitlines()
    if len(ids) != 2:
        return None
    fields = ('{{index .Config.Labels "com.docker.compose.service"}} '
              '{{.HostConfig.NanoCpus}} {{.HostConfig.CpuQuota}} {{.HostConfig.CpuPeriod}} '
              '{{.HostConfig.Memory}} {{.HostConfig.MemorySwap}} {{.State.Pid}} {{.Image}}')
    services = {}
    for line in docker("inspect", "--format", fields, *ids).splitlines():
        service, *nums, image_id = line.split()
        nano, quota, period, memory, memory_swap, pid = map(int, nums)
        cpus = nano / 1e9 if nano else quota / period if quota > 0 and period > 0 else None
        services[service] = {"image_id": image_id, "cpus": cpus, "memory_bytes": memory,
                             "memory_and_swap_bytes": memory_swap, "kernel_cgroup": cgroup_limits(pid)}
    return services if set(services) == set(LIMITS) else None


def verified(services):
    for name, (cpus, memory) in LIMITS.items():
        row = services[name]
        if (row["cpus"], row["memory_bytes"], row["memory_and_swap_bytes"]) != (cpus, memory, memory):
            return False
        kernel = row["kernel_cgroup"]
        if kernel is not None and (kernel["cpus"], kernel["memory_bytes"], kernel["swap_bytes"]) != (cpus, memory, 0):
            return False
    return True


def run_observed(cmd, env, cwd, job):
    host = host_profile()
    observed = None
    with subprocess.Popen(cmd, env=env, cwd=cwd) as process:
        while observed is None and process.poll() is None:
            try:
                observed = observe(job)
            except subprocess.CalledProcessError:
                pass  # a service may be starting or stopping
            if observed is None:
                time.sleep(.4)
        status = process.wait()
    profile = {"host": host, "services": observed or {},
               "resource_limits_verified": observed is not None and verified(observed)}
    job.mkdir(parents=True, exist_ok=True)
    receipt = job / "resources.json"
    receipt.write_text(json.dumps(profile, indent=2) + "\n")
    if status:
        raise subprocess.CalledProcessError(status, cmd)
    if not profile["resource_limits_verified"]:
        raise SystemExit(f"Container resource ceilings not verified: {receipt}")
