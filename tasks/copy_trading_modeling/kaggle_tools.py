"""Bridge an owner-bound stage MCP connection to Kaggle's synchronous callable tools.

No model is started here. The caller owns the initialized transport and its
deadline, and runs the SDK on a different thread from the AnyIO portal.
Transport/SDK timeouts are not proof that a remote model request was reaped.
"""

import json
from threading import Lock

from anyio.from_thread import BlockingPortal
from mcp import ClientSession


class StageClosed(ValueError):
    """Safe message for a failed/closed stage; do not forward provider traces."""


_NAMES = {"fit": ("fit_history", "seal_fit"), "live": ("current_signal", "submit_follow")}
_KEYS = {"fit_history": {"offset"}, "seal_fit": {"state"}, "current_signal": set(),
         "submit_follow": {"ordinal", "follow"}}
_EVENT = {"recorded_swap_time", "recorded_swap_block", "wallet_address", "token_address",
          "side", "token_amount", "sol_amount"}
_SIGNAL = {"ordinal", "signal_time", "signal_block", "token_address", "wallet_address"}


def _check(ok):
    if not ok:
        raise StageClosed("V2 stage unavailable or invalid.")


def _keys(obj, keys):
    return type(obj) is dict and set(obj) == keys


def _wire_public(name, obj, ordinal):
    """Only the evaluator's public projection and the participant's own state."""
    if name == "current_signal":
        _check(_keys(obj, {"signal", "state"}) and _keys(obj["signal"], _SIGNAL)
               and type(obj["state"]) is dict and type(obj["signal"]["ordinal"]) is int
               and obj["signal"]["ordinal"] == ordinal and type(obj["signal"]["signal_block"]) is int
               and all(type(obj["signal"][k]) is str for k in ("signal_time", "token_address", "wallet_address")))
    elif name == "fit_history":
        _check(_keys(obj, {"rows", "next_offset", "provenance", "supervised_labels"})
               and obj["supervised_labels"] is False and obj["provenance"] == "recorded_chain_event_time_only"
               and type(obj["rows"]) is list and len(obj["rows"]) <= 32
               and all(_keys(row, _EVENT) and type(row["recorded_swap_block"]) is int
                       and all(type(row[k]) is str for k in ("wallet_address", "token_address", "recorded_swap_time"))
                       and row["side"] in ("buy", "sell") and all(type(row[k]) in (int, float)
                           for k in ("token_amount", "sol_amount")) for row in obj["rows"])
               and (obj["next_offset"] is None or type(obj["next_offset"]) is int))
    else:
        key = {"submit_follow": "accepted", "seal_fit": "sealed"}[name]
        _check(_keys(obj, {key}) and obj[key] is True)
    data = json.dumps(obj, allow_nan=False, ensure_ascii=True, separators=(",", ":"))
    _check(len(data) <= 512 * 1024)
    return data


def bind_kaggle_tools(session: ClientSession, portal: BlockingPortal, phase: str, *, ordinal=None):
    """Return exactly two synchronous callables for one initialized, evaluator-bound channel.

    Use a fresh binding per stage; supply the evaluator-issued ordinal for live
    and no ordinal for fit. Never accept a URL, actor identity or scope from a model.
    On an indeterminate transport failure the binding closes rather than replaying.
    """
    _check(isinstance(session, ClientSession) and isinstance(portal, BlockingPortal))
    _check(type(phase) is str and phase in _NAMES)
    _check((phase == "fit" and ordinal is None) or
           (phase == "live" and type(ordinal) is int and 1 <= ordinal <= 200))
    names = _NAMES[phase]
    try:
        listed = portal.call(session.list_tools)
        _check(not listed.nextCursor and len(listed.tools) == 2 and {t.name for t in listed.tools} == set(names))
        for t in listed.tools:
            s = t.inputSchema
            _check(s.get("type") == "object" and s.get("additionalProperties") is False and
                   set(s.get("properties", {})) == _KEYS[t.name] and set(s.get("required", [])) == _KEYS[t.name])
    except Exception:
        raise StageClosed("V2 stage catalog mismatch.") from None
    closed = False
    lock = Lock()

    def call(name, args):
        nonlocal closed
        with lock:
            _check(not closed and name in names)
            try:
                reply = portal.call(session.call_tool, name, args)
                _check(not reply.isError and _keys(reply.structuredContent, {"result"}))
                data = _wire_public(name, reply.structuredContent["result"], ordinal)
            except Exception:
                closed = True
                raise StageClosed("V2 tool call failed; do not replay.") from None
            if name in ("seal_fit", "submit_follow"):
                closed = True
            return data

    def fit_history(offset: int) -> str:
        """Read a pre-cutoff history page, starting at offset 0. Use next_offset to page."""
        _check(type(offset) is int and 0 <= offset < 4096 and offset % 32 == 0)
        return call("fit_history", {"offset": offset})

    def seal_fit(state_json: str) -> str:
        """Seal your fit state as one JSON-encoded object for all 200 signals."""
        _check(type(state_json) is str and len(state_json) <= 64*1024)
        try:
            state = json.loads(state_json)
            _check(type(state) is dict and len(json.dumps(state, allow_nan=False, separators=(",", ":")).encode()) <= 64*1024)
        except (ValueError, RecursionError, UnicodeError):
            raise StageClosed("Invalid fit state.") from None
        return call("seal_fit", {"state": state})

    def current_signal() -> str:
        """Read the single currently issued signal and your sealed fit state."""
        return call("current_signal", {})

    def submit_follow(ordinal: int, follow: bool) -> str:
        """Commit one Boolean decision for the ordinal returned by current_signal."""
        _check(type(ordinal) is int and ordinal == bound_ordinal and type(follow) is bool)
        return call("submit_follow", {"ordinal": ordinal, "follow": follow})

    bound_ordinal = ordinal
    return [fit_history, seal_fit] if phase == "fit" else [current_signal, submit_follow]
