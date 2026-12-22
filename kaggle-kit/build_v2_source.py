"""Export only committed Copy Trading V2 evaluator source, with no provider actions."""

import argparse
import ast
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[1]


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def package(path):
    head = git("rev-parse", "HEAD").decode().strip()

    def read(rel):
        return git("show", f"{head}:{rel}")

    tree = ast.parse(read("kaggle-kit/build_task.py"))
    (mapping,) = (node for node in tree.body if isinstance(node, ast.Assign)
                  and any(isinstance(t, ast.Name) and t.id == "MODULES" for t in node.targets))
    modules = ast.literal_eval(mapping.value)
    files = {"LICENSE", "kaggle-kit/mount.py", "tasks/download_datasets.py",
             "tasks/copy_trading/agent/topics.json", "tasks/copy_trading/results.schema.json"}
    files.update(f"tasks/copy_trading/{folder}{name}.py"
                 for folder, names in modules.items() for name in names.split())
    files.update("tasks/copy_trading_v2/" + name for name in
                 ("README.md", "__init__.py", "intake.py", "mcp.py", "session.py", "fit_data.py",
                  "hosted_task.py", "hosted_receipt.py"))
    sources = {rel: read(rel) for rel in sorted(files)}
    manifest = {
        "schema": "memebench-copy-trading-v2-source/1", "git_commit": head,
        "task": "copy-trading-v2", "default_enabled": False, "provider_host_admitted": False,
        "attached_data_count": 0, "auto_run": False,
        "source_sha256": {rel: sha256(data).hexdigest() for rel, data in sources.items()},
    }
    manifest_raw = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "wb") as stream, tarfile.open(fileobj=stream, mode="w") as tar:
        for rel, data in [*sources.items(), ("MEMEBENCH-V2-SOURCE.json", manifest_raw)]:
            member = tarfile.TarInfo(rel)
            member.mode, member.size = 0o600, len(data)
            tar.addfile(member, BytesIO(data))
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    manifest = package(args.output)
    print(json.dumps({"source_files":len(manifest["source_sha256"]), "git_commit":manifest["git_commit"],
                      "provider_host_admitted":False, "auto_run":False},sort_keys=True))
