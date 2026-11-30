"""Read observed replies for one token before a timestamp."""

from ._point_in_time import prior_token_rows

_COLUMNS = ["reply_id", "token_address", "user_address", "reply_timestamp", "text"]


def token_replies(root, token_address, before):
    """Return structured replies strictly before the cutoff, retaining full author addresses.

    The upstream Coin prompt displays only the first six address characters.
    Keeping the recorded address and reply ID lets the agent distinguish authors
    with the same prefix and refer back to individual replies.
    """
    return prior_token_rows(root, "replies", token_address, before,
                            timestamp="reply_timestamp", key="reply_id", columns=_COLUMNS)
