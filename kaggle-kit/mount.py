"""Resolve an explicitly attached MemeBench V8 input without reading sample rows.

These are structural checks, not proof of origin or full file integrity. Review
the saved Notebook's attached dataset (takiwang/meme-bench, version 8) as well.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path

import pyarrow.parquet as pq

from tasks.copy_trading.mcp._data._history_layout import footer_fingerprint
from tasks.copy_trading.mcp._data._row_index_format import HEADER
from tasks.download_datasets import REQUIRED

_INPUT = Path("/kaggle/input")
_SAMPLE = "tasks/copy_trading/copy_trading.parquet"

# Release 8: byte length and the task reader's Parquet footer fingerprint
# (includes schema), or SHA-256 of the fixed index header (includes the
# trading footer fingerprint). No table scan or multi-GB index read.
_V8 = {
    _SAMPLE: (2917203420, "62a44e06ef4a1d1e4f0533de5b79db355db9be16f6cc1f542f7df80071d87687"),
    "launches/launches.parquet": (5989699, "593deaa27e1325d5e6701e1eee9d004a9a4fa5004a439bbbf5b2b6d8a772a93d"),
    "replies/replies.parquet": (54616373, "417145bf3bc767e7afe0fabde1e0d20ec70a8f60aac797c610d422a9a070c5ab"),
    "tokens/tokens.parquet": (6285300, "9763ed3ec2c75cddc4dfb887263659cc6de34cdfcf6d89e5254ce42d38817f43"),
    "transfers/transfers.parquet": (2363990086, "deaf041145e3429df79db6b9a86e7ffd5469d191fe9eae7598c3fda1c798432e"),
    "trading/trading.parquet": (63432380027, "d7d54f489dd2c4b8d9e70eb98366ba173db4fd5cc3f9531eef7075d56b682b34"),
    "trading/coin.index": (4723174416, "1bad772150c8e0a26a87464d20e759773885a98bc3acf63e45d6d0534d90c361"),
    "trading/trader.index": (3329954908, "414151340f86acc019e39a8fd5bc75688cdc684b8ba49bb29e5a29b751ce01fd"),
}


class MountError(ValueError):
    """A safe setup failure, suitable for saved notebook output."""


def _fingerprint(file: Path) -> str:
    with file.open("rb") as stream:
        if file.suffix == ".index":
            return hashlib.sha256(stream.read(HEADER.size)).hexdigest()
        # Bound memory even if an unrelated file advertises a giant footer.
        stream.seek(-8, 2)
        if int.from_bytes(stream.read(4), "little") > 64 * 1024**2:
            raise MountError("Unexpected Parquet footer size. Reattach MemeBench V8.")
    return footer_fingerprint(file)


def resolve_mount(path: str | Path, *, local: bool = False) -> Path:
    """Return the flat data root for an explicit mount or its datasets/ child.

    local=True is for trusted, offline checks outside Kaggle: it permits local
    symlinks and writable volumes while retaining the same release checks.
    """
    try:
        mount = Path(path).resolve(strict=True)
        if not local and _INPUT not in mount.parents:
            raise MountError("Select one attached dataset directory under /kaggle/input.")
        if set(REQUIRED) != set(_V8):
            raise MountError("The task file list changed. Use the kit's pinned commit.")
        roots = [d for d in (mount, mount / "datasets") if (d / _SAMPLE).is_file()]
        if len(roots) != 1 or (roots[0] / "datasets").is_dir():
            raise MountError("Expected one V8 task table at the mount root or under datasets/.")
        root = roots[0]
        if not local and (root.is_symlink() or (root / "trading/trader_swaps/manifest.json").exists()):
            raise MountError("Attach the original Kaggle release without local overrides.")
        for name, (size, digest) in _V8.items():
            file = root / name
            if not file.is_file():
                raise MountError(f"Missing required V8 file: {name}")
            if not local and (file.resolve() != file or not os.statvfs(file).f_flag & os.ST_RDONLY):
                raise MountError("Use the original read-only Kaggle input, not a writable copy or link.")
            if file.stat().st_size != size or _fingerprint(file) != digest:
                raise MountError(f"V8 file metadata mismatch: {name}. Check the attached dataset version.")
        sample = pq.read_metadata(root / _SAMPLE)
        if (sample.num_rows != 15_506_158 or
                (sample.metadata or {}).get(b"copy_trading_release") != b"wallet-coin-min16-roi-v1"):
            raise MountError("Expected the V8 min-16 sample table with replay labels.")
        return root
    except MountError:
        raise
    except (OSError, RuntimeError, ValueError):
        raise MountError("Cannot read the attached input. Check the mount and V8 access.") from None
