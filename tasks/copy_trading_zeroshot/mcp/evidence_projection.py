"""Q1 shared pure evidence masks, applied before any page or image is exposed."""
from hashlib import sha256
from pathlib import Path
from ..agent.contract import EvidenceWithheld, project_page

ARMS = ("full", "no-name-symbol", "no-comments", "no-derived-finance", "no-basic-metadata")
SIGNAL_IDENTITY_POLICY = "launch-tx-initial-metadata-before-signal-v1"
SIGNAL_METADATA_SUPPLEMENT = "datasets/launches/launch_identity_supplement.json"
IDENTITY = frozenset(("name", "symbol"))
LIFECYCLE = frozenset(("launch_block_id", "launch_timestamp", "launch_tx_id", "creator_address",
    "pumpfun_pool_address", "uri", "is_mutable", "offchain_metadata_immutable", "graduated",
    "graduated_time", "graduation_block_id", "seconds_to_graduation",
    "graduation_sol_amount_raw", "graduation_token_amount_raw",
    "has_twitter", "has_telegram", "has_website", "seconds_since_launch",
    "blocks_since_launch", "graduated_before_entry", "name_possibly_changed",
    "first_block", "last_block", "launch_block"))
BASIC_TOOLS = frozenset(("token_metadata", "token_launches", "token_market_summary", "timing_entry_context",
                         "token_early_buy_signals", "token_gradual_bundle_evidence"))
OVERVIEW_TIMING = frozenset(("range_start", "range_end", "n_time_slots", "minutes_per_display_slot",
                             "first_bucket_start", "last_bucket_start", "interval_seconds"))
PRESERVED = {
    "token_market_summary": LIFECYCLE | {"token_address"},
    "timing_entry_context": LIFECYCLE | {"entry_amount_usd", "entry_unit_price_usd"},
}
WITHHELD = {
    "no-comments": frozenset(("token_replies", "token_comment_bot")),
    "no-derived-finance": frozenset(("token_ohlcv", "token_candlestick_chart",
                                      "wallet_rolling_returns", "wallet_closed_projects",
                                      "wallet_open_positions")),
}


def mask_initial_metadata(arm, metadata):
    """Apply the same Q1 metadata treatment to the issued case itself."""
    if arm not in ARMS:
        raise ValueError("Unknown Q1 arm")
    if arm == "no-name-symbol":
        return {key: None if key in IDENTITY else value for key, value in metadata.items()}
    if arm == "no-basic-metadata":
        return {key: value for key, value in metadata.items() if key not in LIFECYCLE}
    return dict(metadata)


def mask_page(arm, name, raw, *, allow_reply_text=True):
    if arm not in ARMS:
        raise ValueError("Unknown Q1 arm")
    if arm == "full":
        return raw  # The canonical runner still validates/project-pages the control.
    page = project_page(name, raw, allow_reply_text=allow_reply_text)
    if name in WITHHELD.get(arm, ()):
        raise EvidenceWithheld
    if arm == "no-name-symbol" and name == "token_metadata":
        # Keep identity-only rows too: pagination and row counts
        # must be identical to the control, even for a tied launch.
        return dict(page, rows=[{k: None if k in IDENTITY else v for k, v in row.items()}
                                for row in page["rows"]])
    if arm == "no-basic-metadata" and name == "token_candlestick_chart":
        # Overview windows start at launch; fixed windows are caller-specified.
        return dict(page, rows=[row if row.get("window_minutes") is not None else
                                {k: v for k, v in row.items() if k not in OVERVIEW_TIMING}
                                for row in page["rows"]])
    if arm == "no-basic-metadata" and name in BASIC_TOOLS:
        keep = lambda k: k not in LIFECYCLE
    elif arm == "no-derived-finance" and name in PRESERVED:
        keep = PRESERVED[name].__contains__
    else:
        return page
    return dict(page, rows=[{k: v for k, v in row.items() if keep(k)} for row in page["rows"]])


WITHHELD_RECEIPT = {"evidence_withheld": True}


def projection_sha256():
    """Bind a Harbor job to the exact immutable projection source."""
    return sha256(Path(__file__).read_bytes()).hexdigest()


def validate_projection(arm="full", expected_sha256=None):
    if arm not in ARMS:
        raise ValueError("Unknown Q1 arm")
    digest = projection_sha256()
    if expected_sha256 is not None and expected_sha256 != digest:
        raise ValueError("Evidence projection source differs from job")
    if arm != "full" and expected_sha256 is None:
        raise ValueError("Masked evidence requires the pinned projection source")
    return arm, digest
