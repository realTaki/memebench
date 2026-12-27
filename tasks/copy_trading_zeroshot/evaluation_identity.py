"""Identify the trusted ZeroShot evaluator independently of its host launcher.

The declared runtime Git commit and profile remain in each result. This check
only guards the grading/data contract used when a sealed ledger is replayed.
"""
from hashlib import sha256
from pathlib import Path
import subprocess

TASK = "tasks/copy_trading_zeroshot"
PROMPT = f"{TASK}/harbor/instruction.md"
SCORER = f"{TASK}/score_run.py"
BATCH = f"{TASK}/harbor_batch.py"

# Explicit evaluator/data boundary, not every script that can launch a run.
CORE_PATHS = tuple(f"{TASK}/{name}" for name in (
    "__init__.py", "benchmark.py", "inputs.py", "task.py", "queue.py", "release.py",
    "prediction.py", "results.schema.json", "api_reference_rates.json", "score_run.py",
    "harbor_batch.py", "harbor_service.py", "mcp", "agent/_timing.py",
    "agent/requirements-mcp.txt", "harbor/tests/test.sh", "harbor/instruction.md",
)) + ("tasks/input_releases.py", "tasks/_harbor/outcome.py", "tasks/_harbor/provider_block.py", "tasks/_harbor/server_roster.py", "datasets/launches/launch_identity_supplement.json")

# One exact migration boundary for still-running sealed v3 jobs. The old
# scorer's entire source blob was reviewed: outside check_configuration (now
# in this host-only helper) and its unused import, the scoring file is byte
# identical. All other source changes, including any change to the new
# scorer blob, are detected. Older archives use their pinned checkout.
PRE_SPLIT_SCORER = "f362ecb2151f51cf710b464b50fb60fd1845b55c7ce567d3249fc7c25ea0cd66"
SPLIT_SCORER = "269f50ba9053932e884c377db2a38534c0b71c7b154163e0a412248f340e8aba"


# Exact host-only receipt admission migration. The two known full blobs
# differ solely in the explicit new review dispatch and resume-source check;
# neither grading nor any MCP-imported function changed.
PRE_TOOL_TRANSPORT_BATCH = "fd927bfd4981a3e3e9e32736333551d75d6164bb07a27503881bb509acbdf953"
TOOL_TRANSPORT_BATCH = "ffc1c9879196d0b396bd5f1c1b4607910a8d8c0e4cd019ccbec82559ee08183b"


def git(root, *args):
    return subprocess.check_output(["git", *args], cwd=root)


def evaluator_identity(*, root, commit=None):
    """Exact file SHA-256 map; commit=None reads the live evaluator files."""
    root = Path(root)
    if commit is None:
        raw = git(root, "ls-files", "--cached", "--others", "--exclude-standard",
                  "-z", "--", *CORE_PATHS)
    else:
        raw = git(root, "ls-tree", "-r", "--name-only", "-z", commit, "--", *CORE_PATHS)
    names = raw.decode().split("\0")
    files = {}
    for name in sorted(set(names)):
        # The retired standalone stdio CLI was not imported by the native
        # Harbor evaluator. Keep historical Git pins; compare runtime sources
        # only when verifying a historical or current scoring receipt.
        if name == f"{TASK}/mcp/__main__.py":
            continue
        if not name or not (name in CORE_PATHS or name.startswith(f"{TASK}/mcp/")
                            and Path(name).suffix in (".py", ".json")):
            continue
        if commit is None and not (root / name).is_file():
            files[name] = None
            continue
        content = (root / name).read_bytes() if commit is None else git(root, "show", f"{commit}:{name}")
        digest = sha256(content).hexdigest()
        if name == BATCH and digest == TOOL_TRANSPORT_BATCH:
            digest = PRE_TOOL_TRANSPORT_BATCH
        files[name] = SPLIT_SCORER if name == SCORER and digest == PRE_SPLIT_SCORER else digest
    return files


def verify_configuration(meta, require, *, root):
    commit = meta["code_commit"]
    rel = Path(meta["configuration"]["path"])
    require(not rel.is_absolute() and ".." not in rel.parts and not str(rel).startswith("-"),
            "Configuration must be a publication-safe relative repository path")
    mode = git(root, "ls-tree", commit, "--", str(rel)).decode()
    require(mode.startswith(("100644 blob ", "100755 blob ")), "Configuration is not a tracked regular file")
    blob = git(root, "show", f"{commit}:{rel}")
    require(sha256(blob).hexdigest() == meta["configuration"]["sha256"],
            "Configuration hash does not match the pinned commit")

    declared = evaluator_identity(root=root, commit=commit)
    actual = evaluator_identity(root=root)
    changed = sorted(name for name in declared.keys() | actual.keys()
                     if declared.get(name) != actual.get(name))
    require(not changed, "Scoring/data protocol differs from declared source: " + ", ".join(changed))

    system = meta["system"]
    prompt = system.get("task_instruction_sha256")
    if system.get("evaluation_protocol") in ("local-query-artifact-native-direct-pnl-v4","local-query-artifact-native-direct-pnl-v5") or prompt is not None:
        require(prompt == declared.get(PROMPT), "Task instruction hash does not match the pinned commit")
