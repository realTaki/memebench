"""Evaluator-side state machine. Keep this object and its files outside the answering process."""

from __future__ import annotations

from hashlib import sha256
import json
import os
from pathlib import Path
from threading import RLock
import time

from .fit_data import FIT_DEFAULT_ROWS, FIT_PAGE, FIT_PAGE_ATTEMPTS, PROVENANCE, FitData
from .intake import COUNT, FIT_NS, LIVE_NS, parse_time, require, unique_pairs

STATE_LIMIT = 64 * 1024
FIRST_SIGNAL_GRACE_NS = 10 * 10**9


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def matches(obj, *keys):
    return type(obj) is dict and set(obj) == set(keys)


class RunFiles:
    """Append-only owner-private decisions and one durable seal for a new, non-resumable run."""

    def __init__(self, directory, *, count=COUNT):
        self.count = count
        self.directory = Path(directory).absolute()
        require(self.directory.parent.resolve(strict=True) == self.directory.parent,
                "run directory must not traverse a symlink")
        self.directory.mkdir(mode=0o700)
        self._fd = os.open(self.directory, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
        self.ledger = os.open("decisions.jsonl", os.O_APPEND | os.O_CREAT | os.O_EXCL | os.O_WRONLY,
                              0o600, dir_fd=self._fd)
        os.fsync(self._fd)

    def _read(self, name, cap):
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=self._fd)
        with os.fdopen(fd, "rb") as file:
            data = file.read(cap + 1)
        require(len(data) <= cap, "private run file exceeds its bound")
        return data

    def _persist_once(self, name, value):
        fd = os.open(name, os.O_CREAT | os.O_EXCL | os.O_WRONLY,
                     0o600, dir_fd=self._fd)
        with os.fdopen(fd, "wb") as file:
            file.write(value)
            file.flush()
            os.fsync(file.fileno())
        os.fsync(self._fd)

    def persist_seal(self, value):
        self._persist_once("fit-state.json", value)

    def persist_hosted_evidence(self, value):
        self._persist_once("hosted-evidence.json", canonical(value))

    def read_seal(self, expected):
        raw = self._read("fit-state.json", STATE_LIMIT)
        require(sha256(raw).hexdigest() == expected, "sealed state changed")
        return json.loads(raw, object_pairs_hook=unique_pairs)

    def append(self, item):
        data = canonical(item) + b"\n"
        require(os.write(self.ledger, data) == len(data), "short decision append")
        os.fsync(self.ledger)

    def read_decisions(self):
        return [json.loads(line, object_pairs_hook=unique_pairs)
                for line in self._read("decisions.jsonl", self.count * 256).splitlines()]

    def close(self):
        os.close(self.ledger)
        os.close(self._fd)


class Session:
    """One sealed fit and sequential 200-signal replay under a single evaluator-owned clock.

    An isolated transport owns actual agent termination at deadline; this object rejects late
    input and refuses to score incomplete, cancelled, or non-durable runs. No participant
    gets a file path, the sample identifier, a score, or a choice of cutoff.
    """

    def __init__(self, roster, fit_data, evaluator, directory, *, clock=time.monotonic_ns):
        bindings = roster.bindings
        require(len(bindings) == COUNT and len({b.sample_id for b in bindings}) == COUNT
                and all(b.ordinal == i and b.time >= roster.cutoff and b.block >= roster.first_block
                        for i, b in enumerate(bindings, 1))
                and all(a.time <= b.time and a.block < b.block for a, b in zip(bindings, bindings[1:])),
                "runner requires the ordered unique roster")
        require(type(fit_data) is FitData, "fit requires an evaluator-owned event history")
        fit_data.validate(roster.cutoff, roster.first_block)
        require(not evaluator.issued, "evaluation already served another run")
        self._roster, self._fit_data, self._evaluation = roster, fit_data, evaluator
        self._fit_pages = {}
        self._clock = clock
        self._files = RunFiles(directory)
        self._lock = RLock()
        self._fit_start = clock()
        self._fit_end = self._fit_start + FIT_NS
        self._live_start = self._live_end = self._sealed_at = self._last_write = None
        self._state_digest = None
        self._phase = "fit"
        self._records = []
        self._case_times = []
        self._issued = self._issued_at = None

    @classmethod
    def from_release(cls, mounts, roster, directory, *, history_size=FIT_DEFAULT_ROWS):
        """Bind to the canonical point-in-time issuer but expose only V2-approved signal fields."""
        from tasks.copy_trading_zeroshot.benchmark import Evaluation

        fit_data = FitData.from_release(mounts, roster.cutoff, roster.first_block, limit=history_size)
        evaluation = Evaluation.from_dataset(mounts.shared, task_dataset=mounts.task)
        return cls(roster, fit_data, evaluation, directory)

    def _now_before(self, deadline):
        now = self._clock()
        if now >= deadline:
            self._phase = "invalid"
            require(False, "evaluator deadline reached")
        return now

    def deadline(self):
        """Trusted transport watchdog only: absolute monotonic nanoseconds, never user-supplied."""
        with self._lock:
            if self._phase == "fit":
                return self._fit_end
            if self._phase == "live":
                if self._live_end is not None:
                    return self._live_end
                # A handoff cannot extend the overall 30+5 minute budget.
                return min(self._fit_end, self._sealed_at + FIRST_SIGNAL_GRACE_NS)
            return None

    def cancel(self):
        with self._lock:
            if self._phase in ("fit", "live"):
                self._phase = "invalid"

    def tool_names(self):
        with self._lock:
            return {"fit": ("fit_history", "seal_fit"),
                    "live": ("current_signal", "submit_follow")}.get(self._phase, ())

    def scope(self):
        """Bind a transport to one phase and ordinal, before exposing it to a participant."""
        with self._lock:
            return self._phase, len(self._records) + 1

    def dispatch_bound(self, scope, tool, args):
        with self._lock:
            require(scope == self.scope(), "case scope expired")
            return self.dispatch(tool, args)

    def dispatch(self, tool, args):
        """Only the four case-bound operations; unknown fields and mismatched ordinals fail closed."""
        with self._lock:
            deadline = self.deadline()
            require(deadline is not None, "run closed")
            self._now_before(deadline)
            require(tool in self.tool_names(), "tool not available in this phase")
            if tool == "fit_history":
                events = self._fit_data.events
                require(matches(args, "offset") and type(args["offset"]) is int
                        and 0 <= args["offset"] < len(events) and args["offset"] % FIT_PAGE == 0,
                        "expected bounded fit page offset")
                offset = args["offset"]
                calls = self._fit_pages.get(offset, 0)
                require(calls < FIT_PAGE_ATTEMPTS, "fit page read budget exhausted")
                rows = [event.visible() for event in events[offset:offset + FIT_PAGE]]
                self._now_before(deadline)
                self._fit_pages[offset] = calls + 1
                next_offset = offset + FIT_PAGE
                return {"rows": rows, "next_offset": next_offset if next_offset < len(events) else None,
                        "provenance": PROVENANCE, "supervised_labels": False}
            if tool == "seal_fit":
                require(matches(args, "state") and type(args["state"]) is dict, "expected a JSON object for fit state")
                require(bool(self._fit_pages), "expose a history page before closing fit")
                raw = canonical(args["state"])
                require(len(raw) <= STATE_LIMIT, "fit state too large")
                self._now_before(deadline)
                try:
                    self._files.persist_seal(raw)
                    finished = self._now_before(deadline)
                except (ValueError, OSError):
                    self._phase = "invalid"
                    raise
                self._state_digest = sha256(raw).hexdigest()
                self._sealed_at, self._phase = finished, "live"
                return {"sealed": True}
            binding = self._roster.bindings[len(self._records)]
            if tool == "current_signal":
                require(matches(args), "the evaluator selects the signal")
                try:
                    if self._issued is None:
                        item = self._evaluation.issue_direct(binding.row_group, binding.offset, binding.sample_id.hex())
                        require(item["sample_id"] == binding.sample_id.hex()
                                and type(item["first_buy_block_id"]) is int
                                and item["first_buy_block_id"] == binding.block
                                and parse_time(item["first_buy_timestamp"]) == binding.time, "issued sample drift")
                        # Do not forward first_trade or any future/derived values.
                        visible = {"ordinal": binding.ordinal, "signal_time": binding.time.isoformat(),
                                   "signal_block": binding.block, "token_address": item["token_address"],
                                   "wallet_address": item["wallet_address"]}
                        require(all(type(visible[k]) is str for k in ("token_address", "wallet_address")),
                                "invalid signal identity")
                    else:
                        visible = self._issued
                    state = self._files.read_seal(self._state_digest)
                    now = self._now_before(deadline)
                except (ValueError, OSError, KeyError):
                    self._phase = "invalid"
                    raise
                if self._live_start is None:
                    self._live_start, self._live_end = now, now + LIVE_NS
                if self._issued is None:
                    self._issued_at = now
                self._issued = visible
                return {"signal": dict(visible), "state": state}
            require(self._issued is not None and self._live_end is not None, "signal has not been issued")
            require(matches(args, "ordinal", "follow") and type(args["ordinal"]) is int
                    and args["ordinal"] == binding.ordinal and type(args["follow"]) is bool,
                    "expected a Boolean decision for the currently issued ordinal")
            decision = {"ordinal": binding.ordinal, "sample_id": binding.sample_id.hex(), "follow": args["follow"]}
            self._now_before(deadline)
            try:
                self._files.append(decision)
                self._last_write = self._now_before(deadline)
            except (ValueError, OSError):
                self._phase = "invalid"
                raise
            self._records.append(decision)
            self._case_times.append((self._issued_at, self._last_write))
            self._issued = self._issued_at = None
            if len(self._records) == COUNT:
                self._phase = "complete"
            return {"accepted": True}

    def verified_receipt(self):
        """Trusted, non-scoring verifier; no per-signal data is exported."""
        with self._lock:
            require(self._phase == "complete" and len(self._records) == COUNT
                    and self._fit_start <= self._sealed_at < self._fit_end
                    and self._live_start < self._fit_end
                    and self._live_start <= self._last_write < self._live_end
                    and self._live_end <= self._fit_start + FIT_NS + LIVE_NS, "incomplete or late run")
            require(self._files.read_decisions() == self._records, "decision ledger readback mismatch")
            self._files.read_seal(self._state_digest)
            fit_rows = sum(min(FIT_PAGE, len(self._fit_data.events) - offset) for offset in self._fit_pages)
            return {"decisions": COUNT, "fit_elapsed_ns": self._sealed_at - self._fit_start,
                    "live_elapsed_ns": self._last_write - self._live_start, "fit_state_verified": True,
                    "distinct_fit_history_rows_exposed": fit_rows}

    def elapsed_live_deadline(self):
        """Owner-only observation; the stage driver must still confirm it has stopped."""
        with self._lock:
            observed = self._clock()
            return (observed if self._live_end is not None and observed >= self._live_end else None)

    def verified_scorer_decisions(self):
        """Owner-only handoff of this run's durable decisions, after completion."""
        with self._lock:
            self.verified_receipt()
            return b"".join(canonical(item) + b"\n" for item in self._records)

    def persist_hosted_evidence(self, parent, *, watchdog_ns=None):
        """Private host record; saved before the provider writes its own raw parent run."""
        from .hosted_receipt import CAPTURE_SCHEMA, checked_parent

        with self._lock:
            checked_parent(parent)
            if watchdog_ns is None:
                self.verified_receipt()
            else:
                require(self._phase == "invalid" and type(watchdog_ns) is int and self._live_end is not None
                        and self._live_end <= watchdog_ns <= self._clock(),
                        "timeout lacks a verified shared watchdog")
                self._files.read_seal(self._state_digest)
                require(self._files.read_decisions() == self._records, "timed out decision ledger changed")
            cases = []
            for b in self._roster.bindings:
                i = b.ordinal - 1
                if i < len(self._case_times):
                    issue, durable = self._case_times[i]
                    status = "accepted"
                elif i == len(self._case_times) and watchdog_ns is not None and self._issued_at is not None:
                    status, issue, durable = "timed_out", self._issued_at, None
                else:
                    status, issue, durable = "not_issued", None, None
                cases.append({
                    "ordinal": b.ordinal,
                    "case_id_sha256": sha256(b"memebench-v2-id-v1\0" + b.sample_id).hexdigest(),
                    "parent_run": parent, "state_sha256": self._state_digest if issue is not None else None,
                    "issued_ns": issue, "durable_ns": durable, "status": status,
                })
            self._files.persist_hosted_evidence({
                "schema": CAPTURE_SCHEMA, "parent_run": parent, "roster_sha256": self._roster.commitment,
                "fit_start_ns": self._fit_start, "fit_seal_ns": self._sealed_at,
                "fit_state_sha256": self._state_digest, "live_start_ns": self._live_start,
                "live_deadline_ns": self._live_end, "watchdog_observed_ns": watchdog_ns, "cases": cases,
            })

    def score(self):
        """Trusted separate call, never registered as a tool; exposes aggregate simulation only."""
        from tasks.copy_trading_zeroshot.score_run import replay_issued

        with self._lock:
            receipt = self.verified_receipt()
            rows = [(d["sample_id"], d["follow"]) for d in self._records]
            summary, _ = replay_issued(self._evaluation, rows)
            self._phase = "scored"
            return {**receipt, "metrics": summary}

    def close(self):
        with self._lock:
            self.cancel()
            self._files.close()
