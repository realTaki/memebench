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


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=Path("."), help="Project root or mounted Kaggle dataset")
    add_queue_options(parser)
    parser.add_argument("--offset", type=int, default=0, help="Skip this many tasks in the original queue")
    args = parser.parse_args(argv)
    from . import CopyTrading
    task = CopyTrading.from_dataset(args.dataset)
    try:
        queue = task_queue(task, seed=args.seed, count=args.count, paper_only=args.paper_only, offset=args.offset)
    except ValueError as exc:
        parser.error(str(exc))
    for sample in queue:
        print(json.dumps(sample, separators=(",", ":"), allow_nan=False))


if __name__ == "__main__":
    main()
