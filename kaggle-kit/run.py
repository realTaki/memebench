#!/usr/bin/env python3
"""Run the official MEMEBench entry from a pinned Kaggle checkout."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
LOCAL_CASE_TIMEOUT = 300
ARMS = {
    "simple-agent+GPT-6-Luna-Medium": ("gpt-6-luna", "OPENAI_API_KEY"),
    "simple-agent+Step-5-Medium": ("step-5", "STEP5_API_KEY"),
    "pi-agent-session+Step-5-Medium": ("step-5", "STEP5_API_KEY"),
    "codex-sdk+Step-5-Medium": ("step-5", "STEP5_API_KEY"),
}
SAFE_ENV = ("PATH", "HOME", "LANG", "LC_ALL", "SSL_CERT_FILE", "SSL_CERT_DIR")


class KitError(Exception):
    pass


def require(condition, message):
    if not condition:
        raise KitError(message)


def source(commit):
    require(re.fullmatch(r"[0-9a-f]{40}", commit), "Set the full lowercase Git commit SHA.")
    head = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, stderr=subprocess.DEVNULL, text=True
    ).strip()
    tracked = subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=no"],
        cwd=ROOT, stderr=subprocess.DEVNULL, text=True,
    )
    require(head == commit and not tracked, "Use a clean checkout at the declared commit.")
    require(Path(__file__).resolve() == ROOT / "kaggle-kit/run.py",
            "Use the runner from that checkout.")


def child_env(tmp):
    env = {k: os.environ[k] for k in SAFE_ENV if k in os.environ}
    env.update(PYTHON=sys.executable, PYTHONDONTWRITEBYTECODE="1", TMPDIR=str(tmp))
    return env


def stage(label, command, env, tmp, stdout=None):
    destination = stdout or tmp / f"{label}.log"
    with destination.open("xb") as out, (tmp / f"{label}.stderr").open("xb") as err:
        run = subprocess.run(command, cwd=ROOT, env=env, stdout=out, stderr=err, check=False)
    require(run.returncode == 0,
            f"{label} stopped (exit {run.returncode}); inspect the private log in {tmp}.")


def read_secret(name):
    if Path("/kaggle/input").is_dir():
        try:
            from kaggle_secrets import UserSecretsClient
            value = UserSecretsClient().get_secret(name)
        except Exception:
            raise KitError("Add the named Kaggle Secret and grant access to this notebook.") from None
    else:
        value = os.environ.get(name)
    require(isinstance(value, str) and bool(value.strip()), "The selected API secret is empty.")
    return value


def authorize(args, model, key, env):
    if args.auth == "subscription_oauth":
        require(model != "step-5", "Step-5 requires its own API key.")
        require(not Path("/kaggle/input").is_dir(),
                "Kaggle OAuth is unverified; use Kaggle Secrets or run OAuth outside Kaggle.")
        require(not args.secret_name and not args.step5_base_url,
                "OAuth does not accept a key or custom API endpoint.")
        require((Path.home() / ".pi/agent/auth.json").is_file(),
                "Use an existing dedicated Pi profile with official Codex OAuth login.")
        env["MEMEBENCH_SIMPLE_AUTH"] = "oauth"
        return "openai"
    if model == "step-5":
        parsed = urlsplit(args.step5_base_url or "")
        require(parsed.scheme == "https" and parsed.hostname and not parsed.username
                and not parsed.password and not parsed.query and not parsed.fragment,
                "Provide the trusted Step-5 HTTPS Responses base URL without credentials.")
        env.update(STEP5_BASE_URL=args.step5_base_url, STEP5_MODEL=model)
        provider = f"stepfun:{parsed.hostname}"
    else:
        require(not args.step5_base_url, "The OpenAI arm uses the official Responses endpoint.")
        env["MEMEBENCH_SIMPLE_AUTH"] = "api-key"
        provider = "openai"
    name = args.secret_name or key
    require(re.fullmatch(r"[A-Z][A-Z0-9_]{0,63}", name), "Use an uppercase secret name.")
    env[key] = read_secret(name)
    return provider


def local_readiness(args):
    require(not Path("/kaggle/input").is_dir(), "Local readiness is not a Kaggle hosted run.")
    require(args.dataset and args.dataset_version == 1 and args.task_dataset_version == 1
            and args.count == 200, "Local readiness requires the two V1 inputs and the paper-200 cohort.")
    require(not (args.allow_live or args.secret_name or args.step5_base_url
                 or args.auth != "api_key" or args.local_trace or args.check_runtime
                 or args.arm != next(iter(ARMS))
                 or args.output != Path("/kaggle/working/results.json")),
            "Local readiness takes no provider, secret, runtime, trace or result output options.")
    command = [sys.executable, "-I", "-B", str(ROOT / "kaggle-kit/local_readiness.py"),
               args.commit, str(args.dataset.absolute())]
    if args.task_dataset is not None:
        command.append(str(args.task_dataset.absolute()))
    # No inherited credentials, MCP endpoints, user site or Python path.
    env = {k: os.environ[k] for k in ("LANG", "LC_ALL") if k in os.environ}
    try:
        run = subprocess.run(command, cwd=ROOT, env=env, capture_output=True,
                             text=True, timeout=LOCAL_CASE_TIMEOUT, check=False)
    except subprocess.TimeoutExpired:
        raise KitError("Local readiness exceeded 300 seconds; no score exported.") from None
    require(run.returncode == 0, "Local readiness stopped during input, MCP or replay checks; no score exported.")
    try:
        receipt = json.loads(run.stdout)
        require(receipt["kind"] == "local-readiness" and receipt["code_commit"] == args.commit
                and receipt["ordinal"] == 1 and receipt["fixed_follow"] is True
                and receipt["model_calls"] == 0 and receipt["metrics"]["scored_cases"] == 1,
                "Local readiness returned an unexpected receipt; no score exported.")
    except (KeyError, TypeError, ValueError):
        raise KitError("Local readiness returned an invalid receipt; no score exported.") from None
    source(args.commit)
    print(json.dumps(receipt, sort_keys=True, allow_nan=False))


def execute(args):
    source(args.commit)
    os.umask(0o077)
    if args.mode == "local-readiness":
        return local_readiness(args)
    tmp = Path(tempfile.mkdtemp(prefix="memebench-kaggle-", dir="/tmp"))
    env = child_env(tmp)
    if args.mode == "smoke":
        stage("Offline smoke", [sys.executable, "-m", "tasks.copy_trading_zeroshot.synthetic_example"], env, tmp)
        shutil.rmtree(tmp)
        print("Offline synthetic MCP smoke passed. No model called; no score exported.")
        return
    from tasks.copy_trading_zeroshot.release import COHORTS, PROTOCOL, dataset_identity
    from tasks.download_datasets import DATASET, VERSION, TASK_DATASET, TASK_VERSION
    require(args.dataset and args.dataset_version == VERSION and args.task_dataset_version == TASK_VERSION,
            f"Use {DATASET} V{VERSION} and {TASK_DATASET} V{TASK_VERSION}; use original checkouts for archives.")
    require(args.count in COHORTS, "Use the agreed 200- or 500-case paper cohort.")
    from mount import MountError, resolve_mount
    try:
        dataset, task_dataset = resolve_mount(args.dataset, args.task_dataset, local=not Path("/kaggle/input").is_dir())
    except MountError as e:
        raise KitError(str(e)) from None
    task_args = ["--task-dataset", str(task_dataset)] if task_dataset is not None else []
    model, key = ARMS[args.arm]
    config_path = Path("benchmarks/copy_trading_zeroshot") / args.arm / "config.json"
    config = (ROOT / config_path).read_bytes()
    specification = json.loads(config)
    harness = args.arm.split("+", 1)[0]
    require(specification == {"harness":harness, "model":model, "reasoning_effort":"medium"},
            "The pinned arm does not match the Kit configuration.")
    cmd = [str(ROOT / config_path.parent / "run.sh"), "--dataset", str(dataset),
           "--seed", "42", "--paper-only", "--count", str(args.count), "--case-timeout", "300", *task_args]
    preview = tmp / "preview.jsonl"
    stage("Queue preview", cmd + ["--preview"], env, tmp, preview)
    rows = preview.read_text().splitlines()
    require(len(rows) == args.count, "The mounted dataset did not supply the requested queue size.")
    queue_sha = hashlib.sha256(preview.read_bytes()).hexdigest()
    print(f"Commit {args.commit}; declared {DATASET} V{VERSION} and {TASK_DATASET} V{TASK_VERSION}; {PROTOCOL}; "
          f"{COHORTS[args.count][0]}/{args.count} identity pairs available; arm {args.arm}; "
          f"seed 42; paper only; {len(rows)} cases; 300s/case; queue SHA-256 {queue_sha}.", flush=True)
    if harness != "simple-agent" and (args.mode == "live" or args.check_runtime):
        require(shutil.which("node", path=env.get("PATH")), "Install pinned Node dependencies.")
        stage(f"{harness} runtime and isolation", ["node", "tasks/copy_trading_zeroshot/providers/step5/runtime.mjs",
                                                  harness, str(dataset), *([str(task_dataset)] if task_dataset is not None else [])], env, tmp)
        print(f"{harness} runtime preflight passed.", flush=True)
    if args.mode == "preview":
        shutil.rmtree(tmp)
        print("Mount and queue preview passed. No model called; no score exported.")
        return
    require(args.allow_live, "Live execution needs explicit --allow-live; preview is free.")
    output = args.output.resolve()
    require(output.name == "results.json" and output.parent.is_dir() and not output.exists(),
            "Choose a new results.json in an existing directory.")
    if Path("/kaggle/input").is_dir():
        require(output == Path("/kaggle/working/results.json"),
                "The Kaggle export is /kaggle/working/results.json.")
    if model != "step-5":
        require(shutil.which("node", path=env.get("PATH")), "Install the pinned Node dependencies first.")
    provider_env = dict(env)
    provider = authorize(args, model, key, provider_env)
    ledger = tmp / "decisions.jsonl"
    stage("Inference", cmd + (["--local-trace"] if args.local_trace else []), provider_env, tmp, ledger)
    del provider_env
    metadata = {
        "schema_version":"memebench.copy_trading.contribution.v1",
        "task":"copy_trading", "code_commit":args.commit,
        "dataset":dataset_identity(),
        "queue":{"seed":42, "count":args.count, "paper_only":True},
        "system":{"provider":provider, "requested_model":model, "returned_model":None,
                  "server_revision":None, "harness":harness, "harness_version":args.commit,
                  "reasoning_effort":"medium", "auth_mode":args.auth},
        "configuration":{"path":config_path.as_posix(), "sha256":hashlib.sha256(config).hexdigest()},
        "protocol":{"prediction":"follow-bool-v1", "scoring":"wallet-coin-replay-gross-buy-v1",
                    "web_search":False, "point_in_time_tools":True},
    }
    meta_path = tmp / "metadata.json"
    meta_path.write_text(json.dumps(metadata))
    scored = tmp / "results.json"
    stage("Scoring", [sys.executable, "-m", "tasks.copy_trading_zeroshot.score_run",
                      "--dataset", str(dataset), *task_args, "--ledger", str(ledger),
                      "--metadata", str(meta_path), "--output", str(scored)], env, tmp)
    source(args.commit)
    content = scored.read_bytes()
    with output.open("xb") as file:
        file.write(content)
    print(f"Exported results.json; auth {args.auth}; SHA-256 {hashlib.sha256(content).hexdigest()}.")
    print(f"Private replay evidence for the current session: {tmp}.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--commit", required=True)
    p.add_argument("--mode", choices=("smoke","preview","live","local-readiness"), default="smoke")
    p.add_argument("--dataset", type=Path)
    p.add_argument("--dataset-version", type=int)
    p.add_argument("--task-dataset", type=Path)
    p.add_argument("--task-dataset-version", type=int)
    p.add_argument("--count", type=int, default=200)
    p.add_argument("--arm", choices=ARMS, default=next(iter(ARMS)))
    p.add_argument("--auth", choices=("api_key", "subscription_oauth"), default="api_key")
    p.add_argument("--secret-name")
    p.add_argument("--step5-base-url")
    p.add_argument("--check-runtime", action="store_true", help="Check installed Pi or Codex runtime during preview")
    p.add_argument("--local-trace", action="store_true", help="Keep private diagnostics in the checkout; use only in a private notebook")
    p.add_argument("--allow-live", action="store_true")
    p.add_argument("--output", type=Path, default=Path("/kaggle/working/results.json"))
    try:
        execute(p.parse_args())
    except KitError as e:
        p.exit(1, f"Kit stopped: {e}\n")
    except (OSError, ValueError, subprocess.CalledProcessError):
        p.exit(1, "Kit stopped: source, mounted data, or output is unavailable.\n")


if __name__ == "__main__":
    main()
