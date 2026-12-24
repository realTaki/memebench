"""AGY API arm, preview-only unless an operator explicitly enables inference."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

ARM = Path(__file__).resolve().parent


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset", required=True, type=Path)
    p.add_argument("--task-dataset", type=Path, help="Separate read-only task dataset containing examples.parquet")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--count", type=int, default=500)
    p.add_argument("--offset", type=int, default=0)
    p.add_argument("--stop-offset", type=int)
    p.add_argument("--case-timeout", type=int, default=300)
    p.add_argument("--auth", choices=("api_key", "subscription_oauth"),
                   help="Required for an actual run; no credential fallback")
    p.add_argument("--subscription-home", type=Path, help="Dedicated, pre-authenticated AGY Home")
    p.add_argument("--agy-bin", type=Path, help="Path to the unmodified official AGY executable")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--preview", action="store_true", help="Default; uses no CLI, login or API")
    group.add_argument("--run-approved", action="store_true", help="Explicit approval to run the selected slice and consume its chosen quota")
    a = p.parse_args()
    end = a.count if a.stop_offset is None else a.stop_offset
    if not 0 <= a.offset <= end <= a.count <= 10_000 or a.count < 1 or not 30 <= a.case_timeout <= 900:
        p.error("Invalid queue bounds or case timeout (30–900 seconds)")
    cmd = [sys.executable, str(ARM.parents[2] / "tasks/copy_trading_zeroshot/runtime/launch.py"), str(ARM),
           "--dataset", str(a.dataset.absolute()), "--seed", str(a.seed),
           "--count", str(a.count), "--offset", str(a.offset), "--stop-offset", str(end),
           "--case-timeout", str(a.case_timeout), "--paper-only"]
    if a.task_dataset is not None:
        cmd.extend(("--task-dataset", str(a.task_dataset.absolute())))
    env = dict(os.environ)
    for k in ("MEMEBENCH_AGY_RUN_APPROVED", "MEMEBENCH_AGY_AUTH", "MEMEBENCH_AGY_SUBSCRIPTION_HOME",
              "MEMEBENCH_AGY_BIN", "MEMEBENCH_AGY_PYTHON"):
        env.pop(k, None)
    if not a.run_approved:
        env.pop("GEMINI_API_KEY", None)
        cmd.append("--preview")
    else:
        if a.stop_offset is None or end <= a.offset or a.auth is None:
            p.error("Inference requires --auth and an explicit nonempty --stop-offset")
        if a.auth == "api_key":
            if a.subscription_home is not None:
                p.error("API mode always uses a fresh Home")
            if not env.get("GEMINI_API_KEY", "").strip():
                p.error("API mode requires GEMINI_API_KEY; no subscription fallback")
        else:
            env.pop("GEMINI_API_KEY", None)
            if a.subscription_home is None or not a.subscription_home.is_dir():
                p.error("Subscription mode requires the dedicated --subscription-home")
            home = a.subscription_home.expanduser().absolute()
            if home != home.resolve() or home.stat().st_uid != os.getuid() or home.stat().st_mode & 0o077:
                p.error("Subscription Home must be a private user-owned directory, without symlinks")
            env["MEMEBENCH_AGY_SUBSCRIPTION_HOME"] = str(home)
        candidate = a.agy_bin or shutil.which("agy")
        if not candidate:
            p.error("Install the official AGY CLI or pass --agy-bin")
        agy = Path(candidate).resolve()
        if not agy.is_file() or not os.access(agy, os.X_OK):
            p.error("--agy-bin must name an executable")
        env.update(MEMEBENCH_AGY_RUN_APPROVED="1", MEMEBENCH_AGY_AUTH=a.auth,
                   MEMEBENCH_AGY_BIN=str(agy), MEMEBENCH_AGY_PYTHON=sys.executable)
        cmd.extend(("--adapter", str(ARM / "run-adapter.sh")))
    return subprocess.call(cmd, env=env)


if __name__ == "__main__":
    sys.exit(main())
