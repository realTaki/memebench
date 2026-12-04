"""Stage and verify three MEMEBench release tables; never replace inputs."""
import argparse
import json
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

RULES = {
    "replies/replies.parquet": (
        ["token_address", "reply_timestamp", "reply_id"], ("profile_image",), 1_191_172
    ),
    "launches/launches.parquet": (
        ["launch_timestamp", "token_address"], ("is_paper_sample",), 33_778
    ),
    "transfers/transfers.parquet": (
        ["token_address", "block_timestamp", "transfer_id"], (), 23_206_955
    ),
}
BATCH_SIZE = 131_072
MAX_PENDING_ROWS = BATCH_SIZE * 8


def assert_order(table, keys, previous=None):
    """Check key order, including the preceding chunk, using adjacent rows."""
    equal = None
    for key in keys:
        values = table[key].combine_chunks()
        if values.null_count:
            raise ValueError(f"null sort key: {key}")
        if previous is not None:
            values = pa.concat_arrays([pa.array([previous[key]], type=values.type), values])
        left, right = values[:-1], values[1:]
        bad = pc.greater(left, right)
        if equal is not None:
            bad = pc.and_(equal, bad)
        if pc.any(bad).as_py():
            raise ValueError(f"out-of-order rows at sort key: {key}")
        equal = pc.equal(left, right) if equal is None else pc.and_(equal, pc.equal(left, right))
    return {key: table[key][-1].as_py() for key in keys}


def chunks(pf, names, prefix):
    """Emit whole prefix groups, retaining only the trailing group across batches."""
    previous = pending = None
    for batch in pf.iter_batches(columns=names, batch_size=BATCH_SIZE, use_threads=False):
        rows = pa.Table.from_batches([batch])
        previous = assert_order(rows, prefix, previous)
        full = rows if pending is None else pa.concat_tables([pending, rows])
        is_tail = None
        for key in prefix:
            matches = pc.equal(full[key], full[key][-1])
            is_tail = matches if is_tail is None else pc.and_(is_tail, matches)
        tail_count = pc.sum(is_tail).as_py()
        stop = len(full) - tail_count
        if stop:
            yield full.slice(0, stop)
        pending = full.slice(stop)
        if len(pending) > MAX_PENDING_ROWS:
            raise ValueError("one sort-prefix group exceeded the memory guard")
    if pending is not None and len(pending):
        yield pending


def identity(path):
    s = path.stat()
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns)


def stage_one(source, output, kind, keys, drops, expected):
    srcid = identity(source)
    pf = pq.ParquetFile(source)
    if pf.metadata.num_rows != expected:
        raise ValueError(f"{kind}: unexpected source row count")
    if kind.startswith("launches/"):
        flags = pf.read(columns=["is_paper_sample", "paper_sample_cohorts"], use_threads=False)
        cohorts = flags["paper_sample_cohorts"]
        if cohorts.null_count or not pc.greater(pc.list_value_length(cohorts), 0).equals(
            flags["is_paper_sample"]
        ):
            raise ValueError("launch cohort flags are not losslessly derivable")
    names = [name for name in pf.schema_arrow.names if name not in drops]
    schema = pa.schema([pf.schema_arrow.field(n) for n in names])
    # Raw replies already have their full key order; the other inputs have the
    # prefix order and only need to sort ties, including ties between batches.
    prefix = keys if kind.startswith("replies/") else keys[:-1]
    order = [(key, "ascending") for key in keys]
    output.parent.mkdir(parents=True, exist_ok=True)
    ledger = []
    prev = None
    with pq.ParquetWriter(output, schema, compression="zstd",
                          sorting_columns=pq.SortingColumn.from_ordering(schema, order)) as sink:
        for rows in chunks(pf, names, prefix):
            sorted_rows = rows
            # Invert the row permutation and compare all values, independently of
            # the physical output scan. This also checks that ties lost no rows.
            if prefix != keys:
                permutation = pc.sort_indices(rows, sort_keys=order)
                sorted_rows = rows.take(permutation)
                original_order = pc.sort_indices(permutation)
                if not sorted_rows.take(original_order).equals(rows):
                    raise ValueError(f"{kind}: changed source values")
            prev = assert_order(sorted_rows, keys, prev)
            ledger.append(len(sorted_rows))
            sink.write_table(sorted_rows, row_group_size=len(sorted_rows))
    result = pq.ParquetFile(output)
    if result.metadata.num_rows != expected or not result.schema_arrow.equals(schema) or len(ledger) != result.num_row_groups:
        raise ValueError(f"{kind}: staged schema, row count or chunk count mismatch")
    prev = None
    replay = iter(chunks(pf, names, prefix))
    for i, count in enumerate(ledger):
        rows = result.read_row_group(i, use_threads=False)
        expect = next(replay)
        if prefix != keys:
            expect = expect.sort_by(order)
        if len(rows) != count or not rows.equals(expect):
            raise ValueError(f"{kind}: staged row group {i} changed")
        prev = assert_order(rows, keys, prev)
    if next(replay, None) is not None:
        raise ValueError(f"{kind}: incomplete replay")
    if identity(source) != srcid:
        raise ValueError(f"{kind}: input changed during audit")
    return dict(path=kind, rows=expected, columns=names, removed=list(drops), sort_keys=keys,
                source_identity=srcid, staged_bytes=output.stat().st_size,
                row_groups_exactly_compared=len(ledger))


def main():
    pa.set_cpu_count(1)
    pa.set_io_thread_count(1)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("staging", type=Path)
    args = parser.parse_args()
    root, stage = args.source.resolve(), args.staging.resolve()
    if root == stage or root in stage.parents:
        raise ValueError("staging must be separate from the data tree")
    stage.mkdir(mode=0o700)
    receipt = [stage_one(root / kind, stage / kind, kind, *rule) for kind, rule in RULES.items()]
    (stage / "verified.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
