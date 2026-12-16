"""Emit the ordered, model-safe copy-trading tasks as JSON Lines."""
import argparse
import json
from pathlib import Path


def add_queue_options(parser, *, count=1):
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--count", type=int, default=count, help="Number of tasks to sample without replacement")
    parser.add_argument("--paper-only", action="store_true", help="Restrict the pool to paper samples before drawing")


def task_queue(task, *, seed=42, count=1, paper_only=False, offset=0):
    """Draw once on a trusted task; each returned sample is ready for task.for_sample()."""
    if type(offset) is not int or not 0 <= offset <= count:
        raise ValueError("offset must be between 0 and count")
    return task.sample(count, seed=seed, scope="paper" if paper_only else "all",
                       min_wallet_prior_tokens=16)[offset:]


def sealed_batch01_queue(task, path, *, offset, count):
    """Load trusted historical positions; verify each sampled identity before issuing it."""
    from collections import defaultdict
    import re
    from .inputs import input_path
    with input_path(path).open("rb") as f:
        doc=json.loads(f.read(131073))
    cases=doc["cases"]
    if doc.get("schema")!="paper-500-v1" or doc.get("batch")!=1 or len(cases)!=500 or not 0<=offset<=count<=500:
        raise ValueError("expected the sealed Batch01 roster")
    selected=defaultdict(list)
    seen=set()
    ev=task.evaluation
    for i,c in enumerate(cases):
        g,o,sid=c["row_group"],c["offset"],c["sample_id"]
        if (c["ordinal"]!=i+1 or type(g) is not int or type(o) is not int
                or not 0<=g<ev.x.num_row_groups or not 0<=o<ev.x.metadata.row_group(g).num_rows
                or not isinstance(sid,str) or not re.fullmatch("[0-9a-f]{32}",sid) or sid in seen):
            raise ValueError("invalid Batch01 case identity")
        seen.add(sid)
        if offset<=i<count:
            selected[g].append((i-offset,o,sid))
    rows=[None]*(count-offset)
    for g,locations in selected.items():
        table=ev.x.read_row_group(g,columns=ev._sample_columns)
        for i,o,sid in locations:
            row=table.slice(o,1).to_pylist()[0]
            if row["sample_id"].hex()!=sid:
                raise ValueError("Batch01 sample does not match this dataset release")
            row["sample_id"]=sid
            row["first_buy_timestamp"]=row["first_buy_timestamp"].isoformat()
            ev.issued[sid]=(g,o,{**row,"first_trade":dict(row["first_trade"])})
            rows[i]=row
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=Path("."), help="Project root or mounted Kaggle dataset")
    parser.add_argument("--task-dataset", type=Path, help="Separate read-only task dataset containing examples.parquet")
    add_queue_options(parser)
    parser.add_argument("--offset", type=int, default=0, help="Skip this many tasks in the original queue")
    args = parser.parse_args(argv)
    from . import CopyTrading
    try:
        task = CopyTrading.from_dataset(args.dataset, task_dataset=args.task_dataset)
        queue = task_queue(task, seed=args.seed, count=args.count, paper_only=args.paper_only, offset=args.offset)
    except ValueError as exc:
        parser.error(str(exc))
    for sample in queue:
        print(json.dumps(sample, separators=(",", ":"), allow_nan=False))


if __name__ == "__main__":
    main()
