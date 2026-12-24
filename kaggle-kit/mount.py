"""Resolve the two pinned, read-only contribution inputs."""
from __future__ import annotations

import os
from pathlib import Path

from tasks.copy_trading_zeroshot.inputs import input_path
from tasks.copy_trading_zeroshot.release import FILES, MountError, verify_files
from tasks.download_datasets import SAMPLE

_INPUT = Path("/kaggle/input")


def _check_readonly_mount(path, files):
    supplied = Path(path).absolute()
    mount = input_path(supplied)
    if supplied != mount or _INPUT not in mount.parents or not mount.is_dir():
        raise MountError("Select the original attached dataset directory under /kaggle/input.")
    for name in files:
        entry = mount / name
        if entry.resolve(strict=True) != entry or not os.statvfs(entry).f_flag & os.ST_RDONLY:
            raise MountError("Use the original read-only Kaggle input, not a writable copy or link.")
    return mount


def resolve_mount(path: str | Path, task_path: str | Path | None = None, *, local: bool = False):
    """Return shared root and optional separate task root after checking both."""
    try:
        if local:
            shared = input_path(path)
            task = input_path(task_path) if task_path is not None else None
        else:
            if task_path is None:
                raise MountError("Attach both shared data and copy-trading examples.")
            shared = _check_readonly_mount(path, (name for name in FILES if name != SAMPLE))
            task = _check_readonly_mount(task_path, ("examples.parquet",))
            if shared == task or shared in task.parents or task in shared.parents:
                raise MountError("Select the two separate Kaggle dataset mounts.")
            if (shared / "trading/trader_swaps/manifest.json").exists():
                raise MountError("Attach the original shared release without local overrides.")
        verify_files(shared, task_dataset=task)
        return shared, task
    except MountError:
        raise
    except (OSError, RuntimeError, ValueError):
        raise MountError("Cannot read the pinned inputs. Check both mounts and dataset access.") from None
