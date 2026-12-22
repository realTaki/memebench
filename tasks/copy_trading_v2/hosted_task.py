"""Disabled hosted V2 entry and a pinned SDK-only offline compatibility harness."""

from dataclasses import dataclass
from hashlib import sha256
from math import isfinite
import os
from pathlib import Path
import sys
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
    """Operator-owned harness wiring, never proof of hosted admission or a Kaggle task argument.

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


def _run_fixture_parent(kbench, llm, host):
    """The arithmetic comparison is local fixture evidence, not production scoring."""
    try:
        mocked_chat, synthetic_evaluator = _require_local_fixture(kbench)
        require(type(llm) is mocked_chat, "local compatibility task requires the pinned mock actor")
    except Rejected as exc:
        raise kbench.tasks.NonRecoverableError(str(exc)) from None
    parent = checked_parent(host.parent())
    session = host.open_session()
    require(type(session) is Session, "expected the trusted V2 session")
    try:
        require(isinstance(session._evaluation, synthetic_evaluator),
                "local compatibility task cannot use a release evaluator")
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


_FIXTURES = {
    "official_v063_mocks": ("MockedChat", "52c3c6241d61c7443e0902489ae47ee2568194fb45e7176833e309e97de1ed34"),
    "synthetic_cases": ("FakeEvaluation", "305939c872d7c4f8efdb684810835f4c9d63fd0bae59e4033905d0aa21424bcb"),
}
_HOST_DISABLED = ("Hosted V2 is not admitted: the SDK provider path must first bind one "
                  "isolated Session, participant drain and the unique scorer receipt.")


def _require_local_fixture(kbench):
    # A user-set mode or a PrivateHost object alone cannot enable the provider.
    # Both pinned fixture modules intentionally stay outside the source pack.
    require(kbench is sys.modules.get("kaggle_benchmarks") and kbench is not None
            and getattr(kbench, "__version__", None) == "0.6.3"
            and os.environ.get("BENCHMARK_MODE") == "TESTING"
            and os.environ.get("PYTHON_DOTENV_DISABLED") == "1"
            and sys.flags.isolated and sys.dont_write_bytecode and not sys.flags.optimize,
            _HOST_DISABLED)
    require(kbench.config.execution_mode is kbench.ExecutionMode.TESTING
            and kbench.config.enable_caching is False and not kbench.llms
            and type(kbench.client) is kbench.clients.InMemoryClient,
            _HOST_DISABLED)
    types = []
    for name, (class_name, expected) in _FIXTURES.items():
        obj = sys.modules.get(name)
        spec = getattr(obj, "__spec__", None)
        path = getattr(obj, "__file__", None)
        require(type(path) is str and spec is not None and spec.origin == path
                and Path(path).is_absolute() and Path(path).name == name + ".py", _HOST_DISABLED)
        try:
            with Path(path).open("rb") as stream:
                source = stream.read((1 << 18) + 1)
        except OSError:
            raise Rejected(_HOST_DISABLED) from None
        cls = getattr(obj, class_name, None)
        require(len(source) <= (1 << 18) and sha256(source).hexdigest() == expected
                and isinstance(cls, type) and cls.__module__ == name, _HOST_DISABLED)
        types.append(cls)
    return tuple(types)


def make_kaggle_task(kbench, host=None, *, retain_private_raw=False):
    """Construct only the pinned local compatibility task; provider execution is disabled.

    The real hosted flow still needs its own operator-approved finalization that
    verifies isolation, cancellation and one scorer receipt before accepting
    a result. It may not return this fixture's direct Session.score replay.
    """
    _require_local_fixture(kbench)  # Reject before decorating or registering a provider task.
    require(host is None or type(host) is PrivateHost, "invalid trusted host configuration")
    require(type(retain_private_raw) is bool and (not retain_private_raw or host is not None),
            "raw run retention requires the private compatibility harness")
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
        return _run_fixture_parent(kbench, llm, host)

    return copy_trading_v2
