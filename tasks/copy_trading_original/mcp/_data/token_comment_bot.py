

# Paper §4.3.4 uses >=2, authors use first-positive at-or-before entry. Here
# Modern uses >=3 known prior reply rows; Original has a separate >=2 decision.# Paper: §4.3.4 flags a coin after more than one model-positive reply.
# Upstream: environ/utils.py:117-132 and scripts/ml_features.py:288-293
# use the earliest positive and treat equality to the trigger as visible.
# MEMEBench: count reply rows strictly before t, flag >=3; a lower bound is
# not an exact count when labels are missing. No model call here.

"""Count offline-classified bot comments visible before a coin's decision time."""

from hashlib import sha256

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.dataset as ds

from ._history_layout import dataset_directory
from ._point_in_time import prior_token_rows

_LABEL = "is_bot_comment"
_LABELS = {"response": "is_bot_comment_response", "decision": "is_bot_comment_decision"}
_SCHEMA = pa.schema([
    ("matched", pa.bool_()),
    ("bot_comment_count", pa.int64()),
    ("visible_reply_count", pa.int64()),
    ("annotated_reply_count", pa.int64()),
    ("unknown_reply_count", pa.int64()),
])


def _legacy_counts(root, token_address, before):
    """Fallback for old releases only: validate sparse labels against visible text."""
    replies = prior_token_rows(
        root, "replies", token_address, before, timestamp="reply_timestamp",
        key="reply_id", columns=["reply_id", "reply_timestamp", "text"], sort_rows=False,
    )
    count = replies.num_rows
    path = dataset_directory(root) / "annotations" / "comment_bot" / "reply_labels_low.parquet"
    if not count or not path.is_file():
        return count, 0, 0
    labels = ds.dataset(path, format="parquet").to_table(
        columns=["reply_id", "reply_timestamp", "text_sha256", "bot"],
        filter=((ds.field("token_address") == token_address)
                & (ds.field("reply_timestamp") <= pc.max(replies["reply_timestamp"]))),
    )
    index = {}
    for row in labels.to_pylist():
        key = (row["reply_id"], row["reply_timestamp"])
        if key in index:
            raise ValueError("duplicate MEMEBench reply annotation")
        index[key] = (row["text_sha256"], row["bot"])
    covered = positive = 0
    for row in replies.to_pylist():
        label = index.get((row["reply_id"], row["reply_timestamp"]))
        if (label is not None and isinstance(row["text"], str) and type(label[1]) is bool
                and sha256(row["text"].encode()).digest() == label[0]):
            covered += 1
            positive += int(label[1])
    return count, covered, positive


def token_comment_bot(root, token_address, before, *, label_source="response"):
    """Return strictly prior counts and the three-or-more threshold for one token.

    bot_comment_count counts known positive reply rows (not authors or distinct
    text); it is exact under complete coverage, otherwise a lower bound.
    matched is True at three known hits, False if even all unknowns could not
    reach three, otherwise null. An embedded label column takes precedence
    over all legacy artifacts, including when individual labels are null.
    Select label_source="decision" explicitly to read the Decisions variant;
    the original Responses reproduction is the default.
    """
    path = dataset_directory(root) / "replies" / "replies.parquet"
    schema = ds.dataset(path, format="parquet").schema
    if label_source not in _LABELS:
        raise ValueError("label_source must be response or decision")
    label = _LABELS[label_source]
    if label_source == "response" and label not in schema.names:
        label = _LABEL
    if label_source == "decision" and label not in schema.names:
        raise ValueError("Decisions labels are unavailable in this replies release")
    if label in schema.names:
        if not pa.types.is_boolean(schema.field(label).type):
            raise ValueError(f"expected a nullable Boolean column: {label}")
        labels = prior_token_rows(
            root, "replies", token_address, before, timestamp="reply_timestamp",
            key="reply_id", columns=[label], sort_rows=False,
        )[label]
        count = len(labels)
        covered = count - labels.null_count
        positive = pc.sum(labels).as_py() or 0
    else:
        count, covered, positive = _legacy_counts(root, token_address, before)
    unknown = count - covered
    matched = True if positive > 2 else False if positive + unknown <= 2 else None
    return pa.Table.from_pylist([{
        "matched": matched, "bot_comment_count": positive, "visible_reply_count": count,
        "annotated_reply_count": covered, "unknown_reply_count": unknown,
    }], schema=_SCHEMA)
