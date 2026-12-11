"""Read strictly point-in-time immutable token metadata and launch/graduation facts."""

from __future__ import annotations

from functools import lru_cache
import re
from urllib.parse import urlparse

import pyarrow as pa
import pyarrow.dataset as ds

from ._history import _cutoff_ticks
from ._history_layout import dataset_directory
from ._point_in_time import _I64_MAX, _I64_MIN, prior_token_rows

_LAUNCH_COLUMNS = [
    "token_address", "launch_block_id", "launch_timestamp", "launch_tx_id", "creator_address",
]
_LAUNCH_OPTIONAL = (
    "pumpfun_pool_address", "graduated_time", "graduation_block_id",
    "graduation_sol_amount_raw", "graduation_token_amount_raw",
)
_IMMUTABLE_URI_SUFFIXES = (
    "ipfs.io", "cf-ipfs.com", "gateway.irys.xyz", "arweave.net",
    "pinata.cloud", "mypinata.cloud", "w3s.link", "nftstorage.link", "ipfs.dweb.link",
)
_MAX_DESCRIPTION_CHARS = 2000

_SCHEMA = pa.schema([
    ("token_address", pa.string()),
    ("launch_block_id", pa.int64()),
    ("launch_timestamp", pa.timestamp("us", tz="UTC")),
    ("launch_tx_id", pa.string()),
    ("creator_address", pa.string()),
    ("pumpfun_pool_address", pa.string()),
    ("name", pa.string()),
    ("symbol", pa.string()),
    ("description", pa.string()),
    ("twitter", pa.string()),
    ("telegram", pa.string()),
    ("website", pa.string()),
    ("has_twitter", pa.bool_()),
    ("has_telegram", pa.bool_()),
    ("has_website", pa.bool_()),
    ("is_mutable", pa.bool_()),
    ("name_possibly_changed", pa.bool_()),
    ("offchain_metadata_immutable", pa.bool_()),
    ("graduated", pa.bool_()),
    ("graduated_time", pa.timestamp("us", tz="UTC")),
    ("graduation_block_id", pa.int64()),
    ("seconds_to_graduation", pa.float64()),
    ("graduation_sol_amount_raw", pa.int64()),
    ("graduation_token_amount_raw", pa.int64()),
])


def _is_immutable_uri(uri: str | None) -> bool:
    if not isinstance(uri, str) or not uri:
        return False
    # An IPFS gateway (including its /ipns/ namespace) can also serve
    # mutable content. Require an actual content identifier / transaction ID.
    try:
        p = urlparse(uri)
        host = (p.hostname or "").lower()
    except ValueError:
        return False
    parts = p.path.strip("/").split("/")
    cid = r"(?:Qm[1-9A-HJ-NP-Za-km-z]{44}|b[a-z2-7]{15,})"
    txid = r"[A-Za-z0-9_-]{43}"
    if p.scheme == "ipfs":
        return re.fullmatch(cid, p.netloc) is not None
    if p.scheme == "ar":
        return re.fullmatch(txid, p.netloc) is not None
    if p.scheme != "https" or not any(host == h or host.endswith("." + h) for h in _IMMUTABLE_URI_SUFFIXES):
        return False
    if len(parts) >= 2 and parts[0] == "ipfs":
        return re.fullmatch(cid, parts[1]) is not None
    if host in {"arweave.net", "gateway.irys.xyz"}:
        return re.fullmatch(txid, parts[0]) is not None
    subdomain = host.partition(".ipfs.")
    return bool(subdomain[1] and re.fullmatch(cid, subdomain[0]))


@lru_cache(maxsize=64)
def _lookup_snapshot(path_str, mtime_ns, size, token_address, before):
    """Select only a strictly prior, dated observation; an ambiguous latest tie is unknown."""
    dataset = ds.dataset(path_str, format="parquet")
    if "fetched_timestamp" not in dataset.schema.names:
        return None
    stamp = dataset.schema.field("fetched_timestamp").type
    if not pa.types.is_timestamp(stamp) or not stamp.tz:
        return None
    ticks = _cutoff_ticks(before, stamp.unit)
    if ticks <= _I64_MIN:
        return None
    filt = (ds.field("token_address") == token_address) & ds.field("fetched_timestamp").is_valid()
    if ticks <= _I64_MAX:
        filt = filt & (ds.field("fetched_timestamp") < pa.scalar(ticks, type=stamp))
    cols = ["fetched_timestamp", "name", "symbol", "onchain_name", "onchain_symbol",
            "uri", "description", "twitter", "telegram", "website", "is_mutable",
            "name_possibly_changed", "metadata_source", "fetch_status"]
    rows = dataset.to_table(columns=[c for c in cols if c in dataset.schema.names], filter=filt)
    if not len(rows):
        return None
    ords = rows["fetched_timestamp"].cast(pa.int64()).to_pylist()
    latest = max(ords)
    selected = [rows.slice(i, 1).drop(["fetched_timestamp"]).to_pylist()[0]
                for i, tick in enumerate(ords) if tick == latest]
    first = selected[0]
    if first.get("fetch_status") != "ok" or any(item != first for item in selected[1:]):
        return None
    return first


def _lookup_token_record(root, token_address, before):
    path = dataset_directory(root) / "tokens" / "tokens.parquet"
    if not path.is_file():
        return None
    st = path.stat()
    return _lookup_snapshot(str(path), st.st_mtime_ns, st.st_size, token_address, before)


def _clean_text(value: str | None, *, limit: int | None = None) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text:
        return None
    if limit is not None and len(text) > limit:
        return text[:limit]
    return text


def token_metadata(root, token_address, before, *, before_block=None):
    """Return point-in-time immutable token metadata and launch/graduation details.

    Only tokens with a launch strictly before the cutoff are returned. Catalog
    fields also require a successful snapshot strictly observed before the decision.
    On-chain name/symbol require is_mutable=False and name_possibly_changed=False.
    Off-chain description and social links additionally require a content-addressed
    immutable URI (IPFS/Arweave/Irys) so post-cutoff server edits cannot leak.
    Graduation details are exposed strictly when graduation precedes the cutoff.
    """
    launches = prior_token_rows(
        root, "launches", token_address, before,
        timestamp="launch_timestamp", key="launch_tx_id",
        columns=_LAUNCH_COLUMNS, block="launch_block_id",
        before_block=before_block, optional_columns=_LAUNCH_OPTIONAL,
    )
    if launches.num_rows == 0:
        return pa.Table.from_pylist([], schema=_SCHEMA)

    before_us = _cutoff_ticks(before, "us")
    meta = _lookup_token_record(root, token_address, before)

    is_mutable = meta.get("is_mutable") if meta is not None else None
    name_changed = meta.get("name_possibly_changed") if meta is not None else None
    onchain_safe = (meta is not None and is_mutable is False and name_changed is False)
    offchain_immutable = bool(onchain_safe and meta.get("metadata_source") == "onchain_metaplex+offchain_json"
                             and _is_immutable_uri(meta.get("uri")))

    if onchain_safe:
        name = _clean_text(meta.get("onchain_name") if "onchain_name" in meta else meta.get("name"), limit=256)
        symbol = _clean_text(meta.get("onchain_symbol") if "onchain_symbol" in meta else meta.get("symbol"), limit=64)
    else:
        name = symbol = None

    if offchain_immutable:
        description = _clean_text(meta.get("description"), limit=_MAX_DESCRIPTION_CHARS)
        twitter = _clean_text(meta.get("twitter"), limit=512)
        telegram = _clean_text(meta.get("telegram"), limit=512)
        website = _clean_text(meta.get("website"), limit=512)
        has_twitter = twitter is not None
        has_telegram = telegram is not None
        has_website = website is not None
    else:
        description = twitter = telegram = website = None
        has_twitter = has_telegram = has_website = None

    has_grad_cols = (
        "graduated_time" in launches.column_names
        and (before_block is None or "graduation_block_id" in launches.column_names)
    )

    out_rows = []
    for row in launches.to_pylist():
        grad_time = row.get("graduated_time")
        grad_block = row.get("graduation_block_id")
        if not has_grad_cols:
            graduated = None
        elif before_us <= _I64_MIN:
            graduated = False
        elif grad_time is None:
            graduated = False
        else:
            grad_us = _cutoff_ticks(grad_time, "us")
            time_ok = True if before_us > _I64_MAX else grad_us < before_us
            block_ok = True if before_block is None else (grad_block is not None and grad_block < before_block)
            graduated = bool(time_ok and block_ok)

        if graduated is True:
            launch_ts = row["launch_timestamp"]
            sec_to_grad = (
                (_cutoff_ticks(grad_time, "us") - _cutoff_ticks(launch_ts, "us")) / 1_000_000.0
                if launch_ts is not None and grad_time is not None else None
            )
            grad_fields = {
                "graduated": True,
                "graduated_time": grad_time,
                "graduation_block_id": grad_block,
                "seconds_to_graduation": sec_to_grad,
                "graduation_sol_amount_raw": row.get("graduation_sol_amount_raw"),
                "graduation_token_amount_raw": row.get("graduation_token_amount_raw"),
            }
        else:
            grad_fields = {
                "graduated": graduated,
                "graduated_time": None,
                "graduation_block_id": None,
                "seconds_to_graduation": None,
                "graduation_sol_amount_raw": None,
                "graduation_token_amount_raw": None,
            }

        out_rows.append({
            "token_address": row["token_address"],
            "launch_block_id": row["launch_block_id"],
            "launch_timestamp": row["launch_timestamp"],
            "launch_tx_id": row["launch_tx_id"],
            "creator_address": row["creator_address"],
            "pumpfun_pool_address": row.get("pumpfun_pool_address"),
            "name": name,
            "symbol": symbol,
            "description": description,
            "twitter": twitter,
            "telegram": telegram,
            "website": website,
            "has_twitter": has_twitter,
            "has_telegram": has_telegram,
            "has_website": has_website,
            "is_mutable": is_mutable,
            "name_possibly_changed": name_changed,
            "offchain_metadata_immutable": offchain_immutable if meta is not None else None,
            **grad_fields,
        })

    return pa.Table.from_pylist(out_rows, schema=_SCHEMA)
