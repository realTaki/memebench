"""Export only committed Copy Trading V2 evaluator source, with no provider actions."""

import argparse
import ast
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import tarfile

ROOT = Path(__file__).resolve().parents[1]


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


# Explicit review list: never discover and silently package new files, raw
# examples, executable wheels, owner settings, or participant records.
TASK_PREFIX = "tasks/copy_trading_modeling/"
V2 = {"README.md", "__init__.py", "fit_data.py", "intake.py", "mcp.py", "session.py",
      "hosted_task.py", "hosted_receipt.py", "hosted_isolation.py", "watchdog.py", "kaggle_tools.py"}
# The local Harbor adapter is a separate distribution; recognize its exact
# files during the audit but never export them into the hosted SDK bundle.
LOCAL_HARBOR = {"harbor_service.py", "harbor/task.toml", "harbor/instruction.md",
                "harbor/environment/Dockerfile", "harbor/environment/docker-compose.yaml",
                "harbor/solution/solve.sh", "harbor/tests/Dockerfile", "harbor/tests/test.sh"}
KIT_PREFIX = "kaggle-kit/compatibility/"
KIT = {"README.md", "check_copy_trading_v2.py", "official_v063_mocks.py", "requirements.in",
       "requirements-linux-aarch64-py312.lock", "SHA256SUMS", "synthetic_cases.py",
       "check_copy_trading_v2_local_isolation.py"}
CANCEL_PREFIX = "hosted_cancellation/"
CANCEL_KIT = {CANCEL_PREFIX + name for name in
              ("adapter.py", "test_adapter.py", "README.md", "requirements.in", "SHA256SUMS")}
KIT_FILES = KIT | CANCEL_KIT
KIT_EXPORTS = {"requirements.in", "requirements-linux-aarch64-py312.lock",
               CANCEL_PREFIX + "adapter.py", CANCEL_PREFIX + "requirements.in"}


def checked_section(head, prefix, names):
    paths = git("ls-tree", "-r", "-z", "--name-only", head, "--", prefix)
    observed = {p.decode("utf-8") for p in paths.split(b"\0") if p}
    wanted = {prefix + name for name in names}
    if observed != wanted:
        raise ValueError("source section changed; explicitly review its file allowlist")
    return wanted


def package(path, *, expected_commit=None):
    head = git("rev-parse", "HEAD").decode().strip()

    if expected_commit is not None and expected_commit != head:
        raise ValueError("checkout HEAD does not match expected full commit")

    def read(rel):
        if Path(rel).is_absolute() or ".." in Path(rel).parts:
            raise ValueError("unsafe release path")
        raw = git("ls-tree", head, "--", rel)
        if raw.split(b"\t", 1)[0].split()[:2] not in ([b"100644", b"blob"], [b"100755", b"blob"]):
            raise ValueError("release member must be a committed regular file")
        return git("show", f"{head}:{rel}")

    tree = ast.parse(read("kaggle-kit/build_task.py"))
    (mapping,) = (node for node in tree.body if isinstance(node, ast.Assign)
                  and any(isinstance(t, ast.Name) and t.id == "MODULES" for t in node.targets))
    modules = ast.literal_eval(mapping.value)
    files = {"LICENSE", "kaggle-kit/mount.py", "tasks/download_datasets.py",
             "tasks/copy_trading_zeroshot/agent/topics.json", "tasks/copy_trading_zeroshot/results.schema.json"}
    files.update(f"tasks/copy_trading_zeroshot/{folder}{name}.py"
                 for folder, names in modules.items() for name in names.split())
    checked_section(head, TASK_PREFIX, V2 | LOCAL_HARBOR)
    files.update(TASK_PREFIX + name for name in V2)
    reviewed_kit = checked_section(head, KIT_PREFIX, KIT_FILES)
    # Keep the release payload free of datasets *and* synthetic scoring
    # fixtures. Operator checks can be reproduced from this exact Git commit.
    # Independently validate the declared SDK kit identities; the separate
    # integration check is pinned below, not part of the SDK kit's own list.
    expected_sums = KIT - {"SHA256SUMS", "check_copy_trading_v2_local_isolation.py"}
    lines = read(KIT_PREFIX + "SHA256SUMS").decode("ascii").splitlines()
    if (len(lines) != len(expected_sums)
            or set(lines) != {f"{sha256(read(KIT_PREFIX + n)).hexdigest()}  {n}" for n in expected_sums}):
        raise ValueError("operator compatibility kit checksum list differs from committed source")
    cancel_sums = CANCEL_KIT - {CANCEL_PREFIX + "SHA256SUMS"}
    lines = read(KIT_PREFIX + CANCEL_PREFIX + "SHA256SUMS").decode("ascii").splitlines()
    if (len(lines) != len(cancel_sums)
            or set(lines) != {f"{sha256(read(KIT_PREFIX+n)).hexdigest()}  {n[len(CANCEL_PREFIX):]}" for n in cancel_sums}):
        raise ValueError("cancellation kit checksum list differs from committed source")
    operator = {KIT_PREFIX + name for name in KIT_EXPORTS}
    files.update(operator)
    scope = [TASK_PREFIX, KIT_PREFIX, "kaggle-kit/build_task.py", "kaggle-kit/build_v2_source.py",
             *sorted(files)]
    if git("status", "--porcelain=v1", "--untracked-files=all", "--", *scope):
        raise ValueError("in-scope local source differs from committed revision")
    sources = {rel: read(rel) for rel in sorted(files)}
    manifest = {
        "schema": "memebench-copy-trading-v2-source/1", "git_commit": head,
        "task": "copy-trading-v2", "default_enabled": False, "provider_host_admitted": False,
        "attached_data_count": 0, "auto_run": False,
        "operator_only_paths": sorted(operator),
        "operator_checks_in_checkout_sha256": {
            rel: sha256(read(rel)).hexdigest() for rel in sorted(reviewed_kit - operator)
        },
        "includes_wheels": False, "includes_credentials": False,
        "participant_mountable": False, "production_model_run_verified": False,
        "source_sha256": {rel: sha256(data).hexdigest() for rel, data in sources.items()},
    }
    manifest_raw = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()
    path = Path(path).absolute()
    parent = path.parent
    st = parent.lstat()
    if (not stat.S_ISDIR(st.st_mode) or parent.resolve(strict=True) != parent
            or st.st_uid != os.geteuid() or st.st_mode & 0o077):
        raise ValueError("choose a pre-existing private output directory (0700)")
    # Publish a complete archive atomically. A pre-existing release is never
    # overwritten, and a failed build never leaves a partial export at path.
    with tempfile.NamedTemporaryFile(dir=parent, prefix=".building-v2-") as stream:
        with tarfile.open(fileobj=stream, mode="w") as tar:
            for rel, data in [*sources.items(), ("MEMEBENCH-V2-SOURCE.json", manifest_raw)]:
                member = tarfile.TarInfo(rel)
                member.mode, member.size = 0o600, len(data)
                tar.addfile(member, BytesIO(data))
        stream.flush()
        os.fsync(stream.fileno())
        os.link(stream.name, path)
        fd = os.open(parent, os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--expect-commit", help="require exact full Git HEAD")
    args = parser.parse_args()
    manifest = package(args.output, expected_commit=args.expect_commit)
    print(json.dumps({"source_files":len(manifest["source_sha256"]), "git_commit":manifest["git_commit"],
                      "provider_host_admitted":False, "auto_run":False},sort_keys=True))
