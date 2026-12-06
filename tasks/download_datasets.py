#!/usr/bin/env python3
"""Install benchmark data or opt-in label recipe assets from a pinned Kaggle release."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

DATASET = "takiwang/meme-bench"
ROOT = Path(__file__).resolve().parents[1]
REQUIRED = (
    "tasks/copy_trading/copy_trading.parquet",
    "launches/launches.parquet", "replies/replies.parquet", "tokens/tokens.parquet",
    "transfers/transfers.parquet", "trading/coin.index", "trading/trader.index",
    "trading/trading.parquet",
)
RECIPES = ("replies/repro_decisions.py", "replies/repro_responses.py")
RECEIPT = ".memebench-kaggle.json"


def cli(*args):
    return subprocess.check_output(["kaggle", "datasets", *args], text=True)


def inventory(handle):
    files, seen, token = {}, set(), ""
    while True:
        args = ("--page-token", token) if token else ()
        raw = cli("files", handle, "--page-size", "200", "--format", "json", *args).strip()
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


def plan(files, *, with_recipes=False):
    prefixes = [p for p in ("", "datasets/") if all(p + n in files for n in REQUIRED)]
    if len(prefixes) != 1:
        raise ValueError("Expected one canonical all-launch release with trading/trading.parquet "
                         "and tasks/copy_trading/copy_trading.parquet. "
                         "This version is legacy, incomplete, or ambiguous; no data downloaded.")
    prefix, = prefixes
    names = REQUIRED + RECIPES if with_recipes else REQUIRED
    missing = [n for n in names if prefix + n not in files]
    if missing:
        raise ValueError("This release is missing the requested label recipes: " + ", ".join(missing))
    return {n: (prefix + n, files[prefix + n]) for n in names}


def safe_path(root, name):
    path = root / name
    if any(p.is_symlink() for p in [path, *path.parents]):
        raise ValueError(f"Refusing symlink in destination: {path}")
    return path


def required_space(items):
    # Kaggle may wrap an individual file in a temporary zip.
    sizes = [size for _, size in items.values()]
    return sum(sizes) + max(sizes)


def install(handle, items, dest):
    # Keep current data and local labeling recipes intact. All remote paths
    # originate from the fixed allowlist, never from user-controlled archive paths.
    dest = dest.absolute()
    receipt = safe_path(dest, RECEIPT)
    paths = {n: safe_path(dest, n) for n in items}
    record = {"dataset": handle, "bytes": {n: size for n, (_, size) in items.items()}}
    if receipt.exists() and json.loads(receipt.read_text()) == record and all(
        paths[n].is_file() and paths[n].stat().st_size == size for n, (_, size) in items.items()
    ):
        print("Already installed:", handle, "at", dest)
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
        for name, (remote, size) in items.items():
            print(f"Downloading {name} ({size:,} bytes)", flush=True)
            subprocess.run(["kaggle", "datasets", "download", handle, "-f", remote,
                            "-p", str(stage), "--unzip"], check=True)
            out = stage / remote
            if out.is_symlink() or not out.is_file() or out.stat().st_size != size:
                raise ValueError(f"Size or path mismatch for {name}")
            if name in RECIPES:
                out.chmod(0o644)  # an inert asset unless deliberately run by its owner
        marker = stage / RECEIPT
        marker.write_text(json.dumps(record, indent=2) + "\n")
        installed = []
        try:
            for name, (remote, _) in items.items():
                out = safe_path(dest, name)
                out.parent.mkdir(parents=True, exist_ok=True)
                os.link(stage / remote, out)  # atomic per file; never replaces an existing path
                installed.append(out)
            os.link(marker, receipt)
        except BaseException:
            for path in reversed(installed):
                path.unlink()
            raise
    print("Installed", handle, "at", dest)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", type=int, help="Kaggle data version (default: resolve latest once)")
    parser.add_argument("--dest", type=Path, default=ROOT / "datasets", help="dataset root (default: repo datasets/)")
    parser.add_argument("--dry-run", action="store_true", help="list the data plan, without writing or downloading files")
    parser.add_argument("--with-recipes", action="store_true",
                        help="include both standalone labeling recipes (never execute them)")
    args = parser.parse_args(argv)
    if args.version is not None and args.version < 1:
        parser.error("--version must be positive")
    try:
        version = args.version or int(json.loads(cli("status", DATASET, "--format", "json"))["current_version_number"])
        handle = f"{DATASET}/{version}"
        print("Checking", handle, flush=True)
        items = plan(inventory(handle), with_recipes=args.with_recipes)
        print(f"{len(items)} data files, {sum(s for _, s in items.values()) / 2**30:.2f} GiB -> {args.dest}")
        if args.dry_run:
            needed = required_space(items)
            print(f"Conservative free-space requirement: {needed:,} bytes ({needed / 2**30:.2f} GiB), "
                  "including the largest temporary zip.")
            print("\n".join(items))
        else:
            install(handle, items, args.dest)
    except FileNotFoundError as exc:
        parser.exit(1, f"{exc}. Install the Kaggle CLI: python -m pip install 'kaggle>=2.2.5'.\n")
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Download stopped: {exc}\n")


if __name__ == "__main__":
    main()
