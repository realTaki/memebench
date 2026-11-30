"""Read observed replies for one token before a timestamp."""

from ._point_in_time import prior_token_rows

_COLUMNS = ["reply_id", "token_address", "user_address", "reply_timestamp", "text"]


def token_replies(root, token_address, before):
    """Return timestamped reply text, without snapshot likes or profile fields."""
    return prior_token_rows(root, "replies", token_address, before,
                            timestamp="reply_timestamp", key="reply_id", columns=_COLUMNS)
