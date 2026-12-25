"""Pinned input releases, file inventory and non-overwriting download installer.

Shared by both download entry points and evaluators; importing this module
does not contact Kaggle or inspect/download any data.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
DATASET, VERSION = "takiwang/memebench", 1
TASK_DATASET, TASK_VERSION = "takiwang/memebench-copytrading-task", 1

SHARED_FILES = (
    "launches/launches.parquet", "replies/replies.parquet", "tokens/tokens.parquet",
    "transfers/transfers.parquet", "trading/coin.index", "trading/trader.index",
    "trading/trading.parquet",
)
RECIPES = ("replies/repro_decisions.py", "replies/repro_responses.py")
# Preserve the V1 scorer's logical key and existing on-disk examples. This
# identifies a released data artifact, not the renamed source-code directory.
SAMPLE = "tasks/copy_trading/examples.parquet"
REQUIRED = (SAMPLE, *SHARED_FILES)
SHARED_DIR = ROOT / "datasets"
TASK_DIR = SHARED_DIR / Path(SAMPLE).parent

RECEIPT = ".memebench-kaggle.json"


def cli(*args):
    return subprocess.check_output(["kaggle", "datasets", *args], text=True)


def inventory(handle):
    files, seen, token = {}, set(), ""
    while True:
        args = ("--page-token", token) if token else ()
        raw = cli("files", handle, "--page-size", "200", "--format", "json", *args).strip()
        # Kaggle CLI 2.2.5 prints its upgrade notice to stdout even with
        # --format json; do not confuse the notice with the file inventory.
        raw = "\n".join(line for line in raw.splitlines()
                        if not line.startswith("Warning: Looks like you're using an outdated `kaggle` version")).strip()
        token = ""
        if raw.startswith("Next Page Token = "):
            header, _, raw = raw.partition("\n")
            token = header.removeprefix("Next Page Token = ").strip()
        for item in json.loads(raw):
            name, size = item["name"], int(item["size"])
            if name in files or size < 0:
                raise ValueError(f"Invalid Kaggle metadata for {name}")
            files[name] = size
        if not token:
            return files
        if token in seen:
            raise ValueError("Kaggle repeated a pagination token")
        seen.add(token)


def plan(handle, names):
    files = inventory(handle)
    missing = [n for n in names if n not in files]
    if missing:
        raise ValueError(f"{handle} missing: " + ", ".join(missing))
    return {name: (handle, name, files[name]) for name in names}


def safe_path(root, name):
    path = root / name
    if any(p.is_symlink() for p in [path, *path.parents]):
        raise ValueError(f"Refusing symlink in destination: {path}")
    return path


def required_space(items):
    # Kaggle may wrap an individual file in a temporary zip.
    sizes = [size for _, _, size in items.values()]
    return sum(sizes) + max(sizes)


def install(items, dest):
    # Keep current data and local labeling recipes intact. All remote paths
    # originate from the fixed allowlist, never from user-controlled archive paths.
    dest = dest.absolute()
    receipt = safe_path(dest, RECEIPT)
    paths = {n: safe_path(dest, n) for n in items}
    record = {"files": {n: {"dataset": handle, "path": remote, "bytes": size}
                        for n, (handle, remote, size) in items.items()}}
    # A prior unified installation may already contain both releases. Reuse
    # complete files without rewriting them; the actual evaluator still
    # verifies release identity and content before grading.
    if all(paths[n].is_file() and paths[n].stat().st_size == size
           for n, (_, _, size) in items.items()):
        previous = json.loads(receipt.read_text()).get("files", {}) if receipt.is_file() else {}
        for n, spec in record["files"].items():
            if n in previous and previous[n] != spec:
                raise ValueError(f"Installed release differs for {n}; use another --dest.")
        verified = all(previous.get(n) == spec for n, spec in record["files"].items())
        status = "installer receipt matches" if verified else "file sizes match; verify release before use"
        print(f"Already present at {dest} ({status})")
        return
    for p in [receipt, *paths.values()]:
        if p.exists():
            raise ValueError(f"{p} already exists; use a fresh --dest for this release. Nothing overwritten.")
    dest.mkdir(parents=True, exist_ok=True)
    needed = required_space(items)
    if shutil.disk_usage(dest).free < needed:
        raise ValueError(f"Allow {needed / 2**30:.1f} GiB free for data and the largest temporary zip.")
    with tempfile.TemporaryDirectory(prefix=".memebench-install-", dir=dest) as tmp:
        stage = Path(tmp)
        for name, (handle, remote, size) in items.items():
            target = stage / name
            download_dir = stage / "download"
            download_dir.mkdir(exist_ok=True)
            print(f"Downloading {name} ({size:,} bytes)", flush=True)
            subprocess.run(["kaggle", "datasets", "download", handle, "-f", remote,
                            "-p", str(download_dir), "--unzip"], check=True)
            out = download_dir / remote
            if out.is_symlink() or not out.is_file() or out.stat().st_size != size:
                raise ValueError(f"Size or path mismatch for {name}")
            if name in RECIPES:
                out.chmod(0o644)  # an inert asset unless deliberately run by its owner
            target.parent.mkdir(parents=True, exist_ok=True)
            out.rename(target)
        marker = stage / RECEIPT
        marker.write_text(json.dumps(record, indent=2) + "\n")
        installed = []
        try:
            for name in items:
                out = safe_path(dest, name)
                out.parent.mkdir(parents=True, exist_ok=True)
                os.link(stage / name, out)  # atomic per file; never replaces an existing path
                installed.append(out)
            os.link(marker, receipt)
        except BaseException:
            for path in reversed(installed):
                path.unlink()
            raise
    print("Installed at", dest)


def download_main(description, dataset, version, dest, files, *, recipes=(), argv=None):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--version", type=int, default=version,
                        help="Kaggle release version (default: %(default)s)")
    parser.add_argument("--dest", type=Path, default=dest,
                        help="release destination (default: %(default)s)")
    parser.add_argument("--dry-run", action="store_true",
                        help="list remote metadata without downloading files")
    if recipes:
        parser.add_argument("--with-recipes", action="store_true",
                            help="include standalone labeling recipes (never execute them)")
    args = parser.parse_args(argv)
    if args.version < 1:
        parser.error("Kaggle versions must be positive")
    try:
        handle = f"{dataset}/{args.version}"
        names = tuple(files) + (tuple(recipes) if getattr(args, "with_recipes", False) else ())
        print("Checking", handle, flush=True)
        items = plan(handle, names)
        print(f"{len(items)} files, {sum(s for _, _, s in items.values()) / 2**30:.2f} GiB -> {args.dest}")
        if args.dry_run:
            needed = required_space(items)
            print(f"Conservative free-space requirement for a fresh install: {needed:,} bytes")
            for local_name, (source, remote_name, size) in items.items():
                target = args.dest / local_name
                status = " (already present; size matches)" if target.is_file() and target.stat().st_size == size else ""
                print(f"{source}:{remote_name} -> {target}{status}")
        else:
            install(items, args.dest)
    except FileNotFoundError as exc:
        parser.exit(1, f"{exc}. Install the Kaggle CLI: python -m pip install 'kaggle>=2.2.5'.\n")
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Download stopped: {exc}\n")
