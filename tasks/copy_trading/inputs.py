"""Input provenance shared by the task, role servers and offline scorers."""
from pathlib import Path

from tasks.download_datasets import REQUIRED


class MountError(ValueError):
    """A safe setup failure, suitable for saved notebook output."""


def input_path(path: Path | str) -> Path:
    """Reject scratch inputs before opening them, including through symlinks."""
    supplied = Path(path).absolute()
    resolved = supplied.resolve()
    if "processing" in supplied.parts or "processing" in resolved.parts:
        raise MountError(
            "processing/ is local scratch, not a benchmark input. Use datasets/ "
            "or a pinned Kaggle mount and keep scoring inputs outside processing/."
        )
    return resolved


def check_dataset_inputs(root: Path) -> Path:
    """Check the mount and each leaf, without requiring unused optional files."""
    root = input_path(root)
    for name in (*REQUIRED, "trading/trader_swaps/manifest.json",
                 "annotations/comment_bot/reply_labels_low.parquet"):
        input_path(root / name)
    return root
