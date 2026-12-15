"""Resolve one explicitly attached, read-only MemeBench contribution dataset."""
from __future__ import annotations

import os
from pathlib import Path

from tasks.copy_trading.inputs import input_path
from tasks.copy_trading.release import FILES, MountError, verify_files

_INPUT = Path("/kaggle/input")
_SAMPLE = "tasks/copy_trading/copy_trading.parquet"


def resolve_mount(path: str | Path, *, local: bool = False) -> Path:
    """Return the flat data root for an explicit mount or its datasets/ child.

    local=True is for trusted, offline checks outside Kaggle: it permits local
    symlinks and writable volumes while retaining the same release checks.
    """
    try:
        mount = input_path(path).resolve(strict=True)
        if not local and _INPUT not in mount.parents:
            raise MountError("Select one attached dataset directory under /kaggle/input.")
        roots = [d for d in (mount, mount / "datasets") if (d / _SAMPLE).is_file()]
        if len(roots) != 1 or (roots[0] / "datasets").is_dir():
            raise MountError("Expected one copy-trading task table at the mount root or under datasets/.")
        root = roots[0]
        if not local and (root.is_symlink() or (root / "trading/trader_swaps/manifest.json").exists()):
            raise MountError("Attach the original Kaggle release without local overrides.")
        if not local:
            for name in FILES:
                file = root / name
                if file.resolve() != file or not os.statvfs(file).f_flag & os.ST_RDONLY:
                    raise MountError("Use the original read-only Kaggle input, not a writable copy or link.")
        verify_files(root)
        return root
    except MountError:
        raise
    except (OSError, RuntimeError, ValueError):
        raise MountError("Cannot read the attached input. Check the mount and dataset access.") from None
