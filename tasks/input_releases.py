"""Release identifiers and file paths shared by downloaders and evaluators."""
from pathlib import Path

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
