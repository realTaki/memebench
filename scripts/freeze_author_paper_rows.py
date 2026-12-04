"""Freeze author-artifact row membership/splits and reference labels offline.

This never infers original membership from MEMEBench's token-cohort flag.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import tempfile

import pandas as pd

REV = "b1cb1bc39974f07fce0f44c343975715215508d3"
KEYS = ["trader_address", "token_address", "first_txn_date"]
REQUIRED = [*KEYS, "date", "num_trades", "label"]


def normalize(frame):
    missing = set(REQUIRED) - set(frame)
    if missing:
        raise ValueError(f"author table missing columns: {sorted(missing)}")
    # Mirrors scripts/ml_preprocess.py: date conversion, complete cases across
    # the full author row, strict label > 0, and 70/85 timestamp quantiles.
    frame = frame.copy()
    frame["date"] = pd.to_datetime(frame["date"], utc=True)
    frame = frame.dropna().sort_values("date", kind="stable").reset_index(drop=True)
    if frame.empty:
        raise ValueError("no complete author rows")
    frame["first_txn_date"] = pd.to_datetime(frame["first_txn_date"], utc=True)
    history = pd.to_numeric(frame["num_trades"], errors="raise")
    if not ((history > 15) & (history % 1 == 0)).all():
        raise ValueError("author feature rows violate the pinned >15 history gate")
    ret = pd.to_numeric(frame["label"], errors="raise")
    if not ret.map(math.isfinite).all():
        raise ValueError("the author profit/return column must be finite")
    if frame.duplicated(KEYS).any():
        raise ValueError("duplicate original join key; settle provenance before use")
    for k in KEYS[:2]:
        if not frame[k].map(lambda v: isinstance(v, str) and bool(v.strip())).all():
            raise ValueError(f"missing author identifier: {k}")
    cutoff_1 = frame["date"].quantile(0.70)
    cutoff_2 = frame["date"].quantile(0.85)
    split = pd.Series("test", index=frame.index)
    split.loc[frame["date"].le(cutoff_2)] = "validation"
    split.loc[frame["date"].le(cutoff_1)] = "train"
    rows = frame[KEYS + ["date", "num_trades"]].assign(paper_split=split)
    ids = (
        hashlib.sha256(json.dumps([trader, token, stamp.isoformat()],
                                  separators=(",", ":")).encode()).hexdigest()
        for trader, token, stamp in rows[KEYS].itertuples(index=False, name=None)
    )
    rows.insert(0, "paper_row_key", list(ids))
    labels = pd.DataFrame({"paper_row_key": rows["paper_row_key"], "author_return": ret,
                           "profitable": ret.gt(0)})
    return rows, labels, cutoff_1, cutoff_2


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def freeze(source, expected_sha, destination, *, source_reference, source_kind):
    if not source_reference.strip():
        raise ValueError("need a verifiable original artifact or code-rebuild reference")
    if destination.exists():
        raise FileExistsError(destination)
    if sha(source) != expected_sha.lower():
        raise ValueError("upstream source SHA-256 mismatch")
    complete = pd.read_csv(source)
    rows, labels, q70, q85 = normalize(complete)
    if sha(source) != expected_sha.lower():
        raise ValueError("upstream source changed while reading")
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix=".paper-freeze-") as tmp:
        stage = Path(tmp)
        rows.to_parquet(stage / "membership.parquet", index=False)
        labels.to_parquet(stage / "evaluator_labels.parquet", index=False)
        for table, expected in (("membership.parquet", rows), ("evaluator_labels.parquet", labels)):
            pd.testing.assert_frame_equal(pd.read_parquet(stage / table), expected)
        receipt = {
            "status": "author rows frozen; not matched to current MEMEBench samples",
            "authority": source_kind,
            "reference": source_reference,
            "upstream_code_revision": REV,
            "source_sha256": expected_sha.lower(),
            "source_row_count": len(complete),
            "complete_case_count": len(rows),
            "splits": rows["paper_split"].value_counts().sort_index().to_dict(),
            "cutoff_70": q70.isoformat(),
            "cutoff_85": q85.isoformat(),
            "tables": {p.name: sha(p) for p in sorted(stage.iterdir())},
        }
        (stage / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
        stage.rename(destination)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("author_csv", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--sha256", required=True, help="independently checked original input SHA-256")
    parser.add_argument("--source-reference", required=True)
    parser.add_argument("--source-kind", choices=("author-artifact", "pinned-author-code-rebuild"), required=True)
    args = parser.parse_args()
    print(json.dumps(freeze(args.author_csv, args.sha256, args.output,
                            source_reference=args.source_reference, source_kind=args.source_kind), indent=2))


if __name__ == "__main__":
    main()
