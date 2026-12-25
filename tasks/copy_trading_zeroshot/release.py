"""Compatibility pins for the copy-trading launch-identity comparison.

Small identity sources are hashed in full. The other Parquet footers and
index headers are compatibility checks, not proof of third-party provenance.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from functools import lru_cache
from pathlib import Path

import pyarrow.parquet as pq

from tasks.copy_trading_zeroshot.inputs import MountError, TASK_FILENAME, check_dataset_inputs, task_directory
from tasks.copy_trading_zeroshot.mcp._data._history_layout import footer_fingerprint
from tasks.copy_trading_zeroshot.mcp._data._row_index_format import HEADER
from tasks.input_releases import DATASET, REQUIRED, SAMPLE, TASK_DATASET, VERSION

PROTOCOL = "launch-identity-raw-v2"
# Exact independently downloaded, numbered task V2 artifact:
# https://www.kaggle.com/datasets/takiwang/memebench-copytrading-task/versions/2
EXAMPLES_V2_SHA256 = "4f367588460616b7f276da68ecbbdaa1fe8e46c8b282a2bd050093b1d97d7699"
EXAMPLES_V2_FILE = (3024516894, "dc7c59ebfd42f081022abb6137e428344c7740b4e3adc48d0e678f77d7d270ef")
EXAMPLES_V2_RELEASE = b"wallet-coin-min16-roi-v2"

TOKENS = "6b18496664b46b5d6f3447eec392b78d78155b92ef5d4d207dd24ff8d64fc07c"
LAUNCHES = "f27e2a6f405929d390fc024f09dbe5fca19b36c101b2ba1d0e91e0f99750ef0f"

# Count -> available name/symbol pairs (including escaped controls), SHA-256 of ordered sample IDs (with
# trailing LFs), SHA-256 of sorted-key JSON token_metadata pages (with LFs).
COHORTS = {
    200: (200, "8a0d4213a4d455ad7e883f902b3101816e953be36357193aa5abe0f64161cf51",
          "870e5a8d9b0913b1f8164d1585cdbf695f706e303697e846674de67969c2a504"),
    500: (499, "4fb5ac5eb743e9f8db7b3590e696ea43b67aba375b1ecb82c54136cd2e1b6e41",
          "e938f41f8b433bb75768ac6b17331cba93620aebf182d41951835bfbcb92003f"),
}

# Release checks: byte length and the task reader's Parquet footer fingerprint
# (includes schema), or SHA-256 of the fixed index header (includes the
# trading footer fingerprint). No table scan or multi-GB index read.
FILES = {
    SAMPLE: (2917203420, "62a44e06ef4a1d1e4f0533de5b79db355db9be16f6cc1f542f7df80071d87687"),
    "launches/launches.parquet": (5989699, "593deaa27e1325d5e6701e1eee9d004a9a4fa5004a439bbbf5b2b6d8a772a93d"),
    "replies/replies.parquet": (54616373, "417145bf3bc767e7afe0fabde1e0d20ec70a8f60aac797c610d422a9a070c5ab"),
    "tokens/tokens.parquet": (5198363, "89a250f1a5fb16c8e3b4e11bd6608081795750d58a927cf7ba01a05d55fd4618"),
    "transfers/transfers.parquet": (2363990086, "deaf041145e3429df79db6b9a86e7ffd5469d191fe9eae7598c3fda1c798432e"),
    "trading/trading.parquet": (63432380027, "d7d54f489dd2c4b8d9e70eb98366ba173db4fd5cc3f9531eef7075d56b682b34"),
    "trading/coin.index": (4723174416, "1bad772150c8e0a26a87464d20e759773885a98bc3acf63e45d6d0534d90c361"),
    "trading/trader.index": (3329954908, "414151340f86acc019e39a8fd5bc75688cdc684b8ba49bb29e5a29b751ce01fd"),
}


def _fingerprint(file: Path) -> str:
    with file.open("rb") as stream:
        if file.suffix == ".index":
            return hashlib.sha256(stream.read(HEADER.size)).hexdigest()
        # Bound memory even if an unrelated file advertises a giant footer.
        stream.seek(-8, 2)
        if int.from_bytes(stream.read(4), "little") > 64 * 1024**2:
            raise MountError("Unexpected Parquet footer size. Reattach the pinned MemeBench release.")
    return footer_fingerprint(file)


def dataset_identity(task_version=1):
    if task_version not in (1,2):
        raise MountError("Unknown examples release")
    return {"ref": DATASET, "version": VERSION,
            "task": {"ref": TASK_DATASET, "version": task_version}}

def examples_version(examples_path):
    """Resolve an actual immutable task table, not a seed-specific side input."""
    path=Path(examples_path)
    if path.is_dir():path=path/TASK_FILENAME
    md=pq.read_metadata(path).metadata or {}
    kind=md.get(b"copy_trading_release")
    if kind==b"wallet-coin-min16-roi-v1":return 1
    if kind==EXAMPLES_V2_RELEASE:return 2
    raise MountError("Unknown task Parquet release")

@lru_cache(maxsize=8)
def _full_digest(path, size, mtime_ns):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for b in iter(lambda:f.read(8*1024*1024),b""):h.update(b)
    return h.hexdigest()

def verify_files(root: Path, task_dataset: Path | None = None):
    root = check_dataset_inputs(root)
    sample_path = task_directory(root, task_dataset) / TASK_FILENAME
    if set(REQUIRED) != set(FILES):
        raise MountError("The task file list changed. Use the pinned commit.")
    task_version=examples_version(sample_path)
    for name, (size, digest) in FILES.items():
        file = sample_path if name == SAMPLE else root / name
        if name==SAMPLE and task_version==2:
            size,digest=EXAMPLES_V2_FILE
        if not file.is_file() or file.stat().st_size != size or _fingerprint(file) != digest:
            source = f"{TASK_DATASET} V{task_version}" if name == SAMPLE else f"{DATASET} V{VERSION}"
            raise MountError(f"Expected {source}: {name} mismatch. Use the original checkout for earlier releases.")
    for name, digest in (("tokens", TOKENS), ("launches", LAUNCHES)):
        if hashlib.sha256((root / name / f"{name}.parquet").read_bytes()).hexdigest() != digest:
            raise MountError(f"Unexpected {name} content. Reattach the pinned MemeBench release.")
    sample = pq.read_metadata(sample_path)
    if sample.num_rows != 15_506_158:
        raise MountError("Expected the min-16 sample table with replay labels.")
    if task_version==2:
        st=sample_path.stat()
        if _full_digest(str(sample_path),st.st_size,st.st_mtime_ns)!=EXAMPLES_V2_SHA256:
            raise MountError("Unexpected V2 examples content")
    return task_version


def ranked(seed, count, paper_only):
    return seed == 42 and paper_only and count in COHORTS


def receipt(commit, count, task_version=1):
    """Private row binding. The review still requires the saved execution."""
    return {"protocol": PROTOCOL if task_version==1 else "launch-identity-examples-v2", "version": VERSION,
            "dataset": dataset_identity(task_version), "commit": commit,
            "count": count, "tokens_sha256": TOKENS,
            "metadata_sha256": COHORTS[count][2] if task_version==1 else EXAMPLES_V2_SHA256}


def verify_cohort_data(task, rows, count):
    """Validate the complete queue, including cases outside a resumed slice."""
    expected, ordered, metadata = COHORTS[count]
    ids = "".join(row["sample_id"] + "\n" for row in rows)
    if len(rows) != count or hashlib.sha256(ids.encode()).hexdigest() != ordered:
        raise MountError("Expected the pinned paper queue (seed 42).")
    ev=getattr(task,"evaluation",task)
    if getattr(ev,"examples_version",1)==2:
        from .mcp._data.initial_token_metadata import issued_initial_metadata
        for sample in rows:
            g,o,_=ev.issued[sample["sample_id"]]
            row=ev.issue_direct(g,o,sample["sample_id"])
            issued_initial_metadata(ev.history_root,row)
        return
    digest = hashlib.sha256()
    visible = 0
    for sample in rows:
        page = task.for_sample(sample)("token_metadata")
        visible += any(r.get("name") and r.get("symbol") for r in page["rows"])
        digest.update(json.dumps(page, sort_keys=True, allow_nan=False).encode() + b"\n")
    if visible != expected or digest.hexdigest() != metadata:
        raise MountError(f"Expected {expected}/{count} identity pairs and the pinned metadata pages.")


def verify_cohort(task, rows, count):
    """Only a real checkout may issue a contribution receipt."""
    verify_cohort_data(task, rows, count)
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=Path(__file__).parent,
                                     text=True, stderr=subprocess.DEVNULL).strip()
    return receipt(commit, count, getattr(getattr(task,"evaluation",task),"examples_version",1))
