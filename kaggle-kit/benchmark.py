"""Kaggle Community Benchmark: MEMEBench paper cohort on split V1 inputs. No personal key."""
from base64 import b85decode
from importlib.util import find_spec
import json
import lzma
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

SOURCE = None
COUNT = 200


def setup(*, native=True):
    # Clean Kaggle Benchmark sessions may lack these public dependencies.
    packages = {"pyarrow": "26.0.1"}
    if native:
        packages["mcp"] = "1.30.0"
    missing = [f"{name}=={pin}" for name, pin in packages.items() if find_spec(name) is None]
    if missing:
        if find_spec("pip"):
            installer = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check"]
        elif uv := shutil.which("uv"):
            installer = [uv, "pip", "install", "--python", sys.executable]
        else:
            raise RuntimeError(f"Install these packages first: {missing}")
        subprocess.run([*installer, "--index-url", "https://pypi.org/simple", *missing], check=True)

    if SOURCE is None:
        root = Path(__file__).resolve().parents[1]
    else:
        root = Path(_temp.name).resolve()
        for name, text in json.loads(lzma.decompress(b85decode(SOURCE))).items():
            file = (root / name).resolve()
            if not file.is_relative_to(root):
                raise ValueError("Invalid source path")
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(text, encoding="utf-8")
    sys.path[:0] = [str(root), str(root / "kaggle-kit")]


def _attached_dataset(ref):
    kaggle_input = Path("/kaggle/input")
    slug = ref.split("/", 1)[1]
    for relative in (f"datasets/{ref}", ref, slug):
        path = kaggle_input / relative
        if path.is_dir():
            return path
    raise FileNotFoundError(f"Attach the pinned Kaggle dataset {ref}.")


def preflight(shared_path=None, task_path=None, *, local=False):
    from mount import resolve_mount
    from tasks.copy_trading_zeroshot import CopyTrading
    from tasks.copy_trading_zeroshot.queue import task_queue
    from tasks.copy_trading_zeroshot.release import COHORTS, verify_cohort_data
    from tasks.download_datasets import DATASET, TASK_DATASET, TASK_VERSION, VERSION

    shared, task_root = resolve_mount(
        shared_path if shared_path is not None else _attached_dataset(DATASET),
        task_path if task_path is not None else (None if local else _attached_dataset(TASK_DATASET)),
        local=local,
    )
    print(f"FILES_OK {DATASET} V{VERSION} and {TASK_DATASET} V{TASK_VERSION}", flush=True)
    task = CopyTrading.from_dataset(shared, task_dataset=task_root)
    rows = task_queue(task, seed=42, count=COUNT, paper_only=True)
    verify_cohort_data(task, rows, COUNT)
    print("COHORT_OK", len(rows), "seed=42 paper_only=True",
          "ordered_sha256", COHORTS[COUNT][1], "metadata_sha256", COHORTS[COUNT][2], flush=True)
    return task, rows


_temp = TemporaryDirectory(prefix="memebench-kaggle-")

# %%
setup()
from copy import copy

from anyio.from_thread import start_blocking_portal
import kaggle_benchmarks as kbench
from mcp.shared.memory import create_connected_server_and_client_session
from pydantic import BaseModel, StrictBool

from tasks.copy_trading_zeroshot.mcp.server import create_server
from tasks.copy_trading_zeroshot.score_run import replay_issued


class Decision(BaseModel, extra="forbid"):
    follow: StrictBool


async def evidence(task, sample):
    """Reduce two read-only MCP pages to anonymous decision-time features."""
    server = create_server(task, sample, "timing", allow_reply_text=False)
    fields = {
        "token_metadata": ("has_twitter", "has_telegram", "has_website", "is_mutable"),
        "timing_entry_context": (
            "seconds_since_launch", "graduated_before_entry", "entry_amount_usd",
            "entry_vs_ath_ratio", "entry_vs_latest_price_ratio", "entry_vs_first_price_multiple",
            "wallet_prior_closed_count", "wallet_median_buy_cost_usd", "entry_size_vs_wallet_median_ratio",
            "token_prior_swap_count", "token_prior_1m_swap_count", "token_prior_5m_swap_count",
            "token_prior_5m_volume_usd", "entry_share_of_prior_5m_volume", "token_prior_5m_buy_volume_share",
            "seconds_since_last_token_swap",
        ),
    }
    values = {}
    async with create_connected_server_and_client_session(server) as session:
        for tool, keys in fields.items():
            result = await session.call_tool(tool, {})
            if result.isError or not result.structuredContent:
                raise ValueError(f"Unavailable {tool}")
            row, = result.structuredContent["rows"]
            for key in keys:
                value = row[key]
                if value is not None and type(value) not in (bool, int, float):
                    raise ValueError("Expected numeric or Boolean evidence")
                values[key] = float(f"{value:.4g}") if type(value) is float else value
    return json.dumps(values, separators=(",", ":"), allow_nan=False)


INSTRUCTION = (
    "Historical simulation. Decide whether to copy a wallet at its first token purchase. "
    "Maximize total realized USD profit, not classification accuracy. If you follow, the first buy "
    "costs $1, subsequent buys use the same scale, and sells mirror the wallet's position fractions. "
    "Skipping earns $0. Use only these first-buy and earlier features; null means unknown. "
    "Return a JSON object with follow set to true or false.\n"
)


@kbench.task(
    name="MEMEBench Copy Trading",
    description="Copy-trading-zeroshot: independent decisions on 200 paper cases (seed 42), "
                "with a five-minute model-request timeout per case and fixed point-in-time MCP "
                "features. Score: total replay P&L (USD); higher is better.",
)
def memebench_copy_trading(llm) -> float:
    stage = "release preflight"
    try:
        task, rows = preflight()
        # Kaggle's default Model Proxy uses an OpenAI-compatible SDK client.
        # Never modify the notebook's shared model or retry failed requests.
        stage = "Kaggle Model Proxy"
        model = copy(llm)
        model.client = llm.client.with_options(max_retries=0, timeout=300)
        decisions = []
        with start_blocking_portal() as portal:
            for ordinal, sample in enumerate(rows, 1):
                stage = f"case {ordinal}: MCP"
                features = portal.call(evidence, task, sample)
                stage = f"case {ordinal}: model"
                with kbench.chats.new(f"Case {ordinal}"):
                    answer = model.prompt(INSTRUCTION + features, schema=Decision)
                if type(answer.follow) is not bool:
                    raise ValueError("Expected a Boolean follow decision")
                decisions.append((sample["sample_id"], answer.follow))
                if ordinal % 10 == 0:
                    print(f"Decisions: {ordinal}/{COUNT}", flush=True)
        stage = "complete replay"
        if len(decisions) != COUNT:
            raise ValueError("Incomplete cohort")
        metrics, _ = replay_issued(task.evaluation, decisions)
    except Exception as exc:
        # Kaggle batch mode may otherwise persist a partial trace or an assertion score.
        raise kbench.tasks.NonRecoverableError(
            f"MEMEBench stopped at {stage} ({type(exc).__name__}); no score."
        ) from None
    print(f"Followed {metrics['followed_cases']}/{COUNT}. "
          f"Simulated purchases: USD {metrics['gross_buy_usd']:.2f}; "
          f"realized P&L: USD {metrics['realized_pnl_usd']:+.2f}.")
    return float(metrics["realized_pnl_usd"])


# %%
run = memebench_copy_trading.run(kbench.llm)
