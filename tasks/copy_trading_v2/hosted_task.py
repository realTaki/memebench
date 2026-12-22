"""One private Kaggle V2 parent; no source upload, registration at import, or default model."""

from dataclasses import dataclass
from math import isfinite
from threading import Lock
from typing import Callable

from .hosted_receipt import checked_parent
from .intake import COUNT, Rejected, load_roster, require, resolve_mounts
from .mcp import create_stage_server
from .session import Session


class StageExpired(TimeoutError):
    """The owner supervisor confirmed cancellation and drained the participant at this time."""

    def __init__(self, observed_ns):
        super().__init__("stage watchdog expired")
        self.observed_ns = observed_ns


@dataclass(frozen=True)
class PrivateHost:
    """Operator-wired, already-admitted host, never a Kaggle task argument.

    drive(llm, mcp_server, phase, ordinal, deadline) owns isolation, MCP serving,
    and hard cancellation. The evaluator passes a Server, never a dataset or
    Session. The driver must stop its worker/channel before returning and must
    follow deadline() as the first live tool starts the shared clock.
    """

    parent: Callable
    open_session: Callable
    drive: Callable


def kaggle_ci_parent(context):
    """Match the linked Kaggle ci serializer; verify this hook on any installed SDK."""
    run = getattr(context, "run", None)
    parent_context = getattr(context, "parent", None)
    task = getattr(run, "task", None)
    run_id = getattr(run, "id", None)
    # Task.run enters the run, then opens a child chat inheriting that SAME run.
    # Skip those chat contexts, not an outer context with a different Run.
    if run is not None:
        for _ in range(32):
            if getattr(parent_context, "run", None) is not run:
                break
            parent_context = getattr(parent_context, "parent", None)
    require(getattr(task, "name", None) == "copy-trading-v2" and type(run_id) is str
            and run_id.strip() and getattr(parent_context, "run", None) is None,
            "expected one top-level Kaggle V2 run context")
    return checked_parent({"field": "pyRunId", "value": f"{task.name}-{run_id}"})


def release_session_factory(shared, examples, roster_path, roster_sha256, private_run_directory):
    """Use only the already-approved original mounted release, never local-fixture fallback."""
    def open_session():
        mounts = resolve_mounts(shared, examples)
        roster = load_roster(mounts, roster_path, roster_sha256)
        return Session.from_release(mounts, roster, private_run_directory)
    return open_session


def stop_live(session, parent, observed):
    session.cancel()
    session.persist_hosted_evidence(parent, watchdog_ns=observed)
    raise Rejected("shared live window expired; no score") from None


def run_parent(llm, host):
    """Run exactly one fit and the same Session's 200 sequential MCP cases."""
    parent = checked_parent(host.parent())
    session = host.open_session()
    require(type(session) is Session, "expected the trusted V2 session")
    try:
        host.drive(llm, create_stage_server(session), "fit", None, session.deadline)
        require(session.scope() == ("live", 1), "fit did not seal exactly once")
        for ordinal in range(1, COUNT + 1):
            require(session.scope() == ("live", ordinal), "host attempted to skip a live case")
            if (observed := session.elapsed_live_deadline()) is not None:
                stop_live(session, parent, observed)
            try:
                host.drive(llm, create_stage_server(session), "live", ordinal, session.deadline)
            except StageExpired as exc:
                stop_live(session, parent, exc.observed_ns)
            except Rejected:
                if (observed := session.elapsed_live_deadline()) is not None:
                    stop_live(session, parent, observed)
                raise
            expected = ("complete", COUNT + 1) if ordinal == COUNT else ("live", ordinal + 1)
            if session.scope() != expected:
                if (observed := session.elapsed_live_deadline()) is not None:
                    stop_live(session, parent, observed)
                raise Rejected("driver returned without accepting its issued case")
        session.persist_hosted_evidence(parent)
        metrics = session.score()["metrics"]
        result = metrics["realized_pnl_usd"]
        require(type(result) in (int, float) and isfinite(result), "invalid trusted simulated score")
        return float(result)
    finally:
        session.close()


def make_kaggle_task(kbench, host=None, *, retain_private_raw=False):
    """Use the SDK's ordinary single-task API only when an owner wires a host.

    The injected driver, isolated model request cancellation, and private raw
    retention still have to be verified on the actual approved hosting surface.
    There is no automatic .run(), .evaluate(), or hosted task publication here.
    """
    require(host is None or type(host) is PrivateHost, "invalid trusted host configuration")
    require(type(retain_private_raw) is bool and (not retain_private_raw or host is not None),
            "raw run retention requires an admitted private host")
    lock = Lock()
    consumed = False

    @kbench.task(name="copy-trading-v2", store_task=False, store_run=retain_private_raw)
    def copy_trading_v2(llm) -> float:
        """One 30-minute fit stage and one five-minute window for 200 ordered signals."""
        nonlocal consumed
        with lock:
            if host is None or consumed:
                raise kbench.tasks.NonRecoverableError("V2 host missing or this parent was already used.")
            consumed = True
        return run_parent(llm, host)

    return copy_trading_v2
