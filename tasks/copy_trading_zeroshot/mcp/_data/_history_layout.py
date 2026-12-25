"""On-disk schema and layout required by MEMEBench history readers."""

from pathlib import Path
import hashlib
import struct
import zlib

import pyarrow as pa

from ...inputs import check_dataset_inputs, input_path

VERIFICATION_FIELDS = ('input_is_verified', 'output_is_verified')

INDEX_VERSION = 1
INDEX_DIR = "history-index"
MINT_DB = "mints.sqlite"
SCHEMA_FILE = "trading-schema.arrow"
MANIFEST = "manifest.json"
TRADER_DIR = "by-trader"
TIME = "block_timestamp"
BLOCK = "block_id"
INPUT = "input_token_address"
OUTPUT = "output_token_address"
TRADER = "trader_address"
IDENTITY = "ez_swaps_id"
SORT_HISTORY = [(TIME, "ascending"), (IDENTITY, "ascending")]
SORT_BLOCK_HISTORY = [(BLOCK, "ascending"), (IDENTITY, "ascending")]
SORT_TRADER = [(TRADER, "ascending"), *SORT_HISTORY]
BENCHMARK_PROFILE = "benchmark"
RAW_PROFILE = "raw"
RAW_TRADING_COLUMNS = frozenset(('dex', 'block_id', 'block_timestamp', 'tx_id', 'log_index', 'trader_address', 'input_token_address', 'input_amount', 'input_amount_usd', 'input_is_verified', 'output_token_address', 'output_amount', 'output_amount_usd', 'output_is_verified', 'ez_swaps_id'))
PROFILE_COLUMNS = {
    BENCHMARK_PROFILE: RAW_TRADING_COLUMNS - set(VERIFICATION_FIELDS),
    RAW_PROFILE: RAW_TRADING_COLUMNS,
}


def dataset_directory(root: Path | str) -> Path:
    """Resolve a project root or a Kaggle mount containing the data directly."""
    root = input_path(root)
    nested = root / "datasets"
    data = root if not nested.is_dir() and (root / "trading").is_dir() else nested
    return check_dataset_inputs(data)


def trading_files(root: Path) -> list[Path]:
    return sorted(path for path in root.glob("trading__merged__part-*.parquet") if path.is_file())


def validate_profile(schema_profile: str) -> None:
    if not isinstance(schema_profile, str) or schema_profile not in PROFILE_COLUMNS:
        raise ValueError(f"unknown trading schema profile: {schema_profile!r}; expect benchmark or raw")


def validate_verification_types(schema: pa.Schema) -> None:
    for name in VERIFICATION_FIELDS:
        if not pa.types.is_boolean(schema.field(name).type):
            raise ValueError(f"{name} must have an Arrow boolean type")


def validate_schema(schema: pa.Schema, schema_profile: str = BENCHMARK_PROFILE) -> None:
    validate_profile(schema_profile)
    expected = PROFILE_COLUMNS[schema_profile]
    names = set(schema.names)
    if len(schema) != len(expected) or names != expected:
        direction = (
            "project merged v3 before building a benchmark index; raw access is explicit"
            if schema_profile == BENCHMARK_PROFILE
            else "use the original merged v3 trading shards for raw access"
        )
        raise ValueError(
            f"{schema_profile} trading requires exactly {len(expected)} columns; "
            f"missing={sorted(expected - names)}, unexpected={sorted(names - expected)}; {direction}"
        )
    if schema_profile == RAW_PROFILE:
        validate_verification_types(schema)
    if not pa.types.is_timestamp(schema.field(TIME).type):
        raise ValueError(f"{TIME} must have an Arrow timestamp type")
    for name in (INPUT, OUTPUT, TRADER):
        dtype = schema.field(name).type
        if not (pa.types.is_string(dtype) or pa.types.is_large_string(dtype)):
            raise ValueError(f"{name} must have an Arrow string type")


def validate_block_type(schema: pa.Schema) -> None:
    if not pa.types.is_signed_integer(schema.field(BLOCK).type):
        raise ValueError(f"{BLOCK} must have an Arrow signed integer type for block history")


def bucket_id(address: str, count: int) -> int:
    # Fixed across Python processes and machines, unlike hash().
    return zlib.crc32(address.encode("utf-8")) % count


def bucket_path(root: Path, bucket: int) -> Path:
    return root / TRADER_DIR / f"{bucket:04d}"


def footer_fingerprint(path: Path) -> str:
    """Fast structural identity for an immutable mounted Parquet input."""
    with input_path(path).open("rb") as file:
        file.seek(-8, 2)
        size = file.tell() + 8
        footer = file.read(8)
        length, magic = struct.unpack("<I4s", footer)
        if magic != b"PAR1" or length > size - 12:
            raise ValueError(f"invalid Parquet footer: {path}")
        file.seek(-8 - length, 2)
        return hashlib.sha256(f"{size}:".encode() + file.read(length) + footer).hexdigest()
