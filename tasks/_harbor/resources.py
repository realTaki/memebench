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


def observe(trial):
    # Harbor v0.15 names the Compose project after its trial directory.
    ids = docker("ps", "-q", "--filter", f"label=com.docker.compose.project={trial.name.lower()}").splitlines()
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


def run_observed(cmd, env, cwd, job, *, expected_trials=1):
    host = host_profile()
    receipts = {}
    with subprocess.Popen(cmd, env=env, cwd=cwd) as process:
        while len(receipts) < expected_trials and process.poll() is None:
            for directory in job.glob("*__*"):
                if not directory.is_dir() or directory.name in receipts:
                    continue
                try:
                    observed = observe(directory)
                except subprocess.CalledProcessError:
                    continue  # a service may be starting or stopping
                if observed is not None:
                    receipts[directory.name] = observed
                    (directory / "resources.json").write_text(json.dumps(observed, indent=2) + "\n")
            if len(receipts) < expected_trials:
                time.sleep(.4)
        status = process.wait()
    ok = len(receipts) == expected_trials and all(verified(s) for s in receipts.values())
    profile = {"host": host, "resource_limits_verified": ok}
    if expected_trials == 1 and len(receipts) == 1:
        profile["services"] = next(iter(receipts.values()))
    else:
        profile.update(expected_trials=expected_trials, trials=receipts)
    job.mkdir(parents=True, exist_ok=True)
    receipt = job / "resources.json"
    receipt.write_text(json.dumps(profile, indent=2) + "\n")
    if status:
        raise subprocess.CalledProcessError(status, cmd)
    if not ok:
        raise SystemExit(f"Container resource ceilings not verified: {receipt}")
