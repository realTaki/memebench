"""Linux process watchdog for an owner-controlled, already-isolated, local V2 worker.

The absolute deadline comes from Session.deadline, not from the model or the
case ordinal. A separate subreaper enforces the last deadline even if its
caller stalls, and drains adopted descendants (including new process groups).
Terminate a local inference worker, or an isolated transport to one; draining
a client process alone does NOT establish cancellation of a remote model job.
"""
import ctypes
import fcntl
from dataclasses import dataclass
import json
import os
from pathlib import Path
import select
import signal
import stat
import subprocess
import sys
import time

TICK = .005
MAX_PACKET = 1024


class WorkerError(RuntimeError):
    pass


@dataclass(frozen=True)
class Receipt:
    status: str
    exit_code: int
    reaped: int
    killed: int
    observed_ns: int
    drained_ns: int
    nonzero_descendants: int = 0


def _send(fd, obj):
    frame = json.dumps(obj, separators=(",", ":")).encode("ascii")
    if len(frame) > MAX_PACKET or os.write(fd, frame.ljust(MAX_PACKET)) != MAX_PACKET:
        raise WorkerError("invalid supervisor frame")


def _recv(fd):
    frame = os.read(fd, MAX_PACKET)
    if len(frame) != MAX_PACKET:
        raise EOFError
    return json.loads(frame)


def _child_pids():
    return [int(s) for s in Path('/proc/thread-self/children').read_text().split()]


def _drain(leader, status, observed, prior=None):
    """All children belong solely to this fresh, dedicated, single-thread subreaper."""
    reaped = 0 if prior is None else 1
    code = prior
    killed = set()
    nonzero_descendants = 0
    while True:
        try:
            pid, w = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            break
        if pid:
            reaped += 1
            if pid == leader:
                code = os.waitstatus_to_exitcode(w)
            elif os.waitstatus_to_exitcode(w) != 0:
                nonzero_descendants += 1
            continue
        for i in _child_pids():
            # Only direct, unreaped children. None can be recycled before we
            # wait for it; use a pidfd to keep the signal target stable.
            try:
                fd = os.pidfd_open(i)
                try:
                    signal.pidfd_send_signal(fd, signal.SIGKILL)
                    killed.add(i)
                finally:
                    os.close(fd)
            except ProcessLookupError:
                pass
        time.sleep(TICK)
    if code is None:
        raise WorkerError("missing direct worker status")
    if status == "finished" and (reaped != 1 or killed):
        status = "unclosed_children"
    return Receipt(status, code, reaped, len(killed), observed, time.monotonic_ns(), nonzero_descendants)


def _guardian(inbox, outbox, initial, pass_fds, worker_argv, stdin_fd, stdout_fd):
    # PR_SET_CHILD_SUBREAPER affects this supervisor only, never the caller.
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(36, 1, 0, 0, 0):
        raise OSError(ctypes.get_errno(), "subreaper unavailable")
    _child_pids()
    if not hasattr(signal, "pidfd_send_signal") or not hasattr(os, "pidfd_open"):
        raise WorkerError("pidfd supervision unavailable")
    if time.monotonic_ns() >= initial:
        now = time.monotonic_ns()
        _send(outbox, Receipt("expired_before_spawn", 0, 0, 0, now, now).__dict__)
        return
    # The worker inherits only its explicit transport descriptors and the
    # caller's explicitly supplied minimal environment, not the control link.
    proc = subprocess.Popen(worker_argv, stdin=stdin_fd if stdin_fd >= 0 else subprocess.DEVNULL,
                            stdout=stdout_fd if stdout_fd >= 0 else subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, pass_fds=pass_fds, start_new_session=True)
    for fd in (stdin_fd, stdout_fd):
        if fd >= 0:
            os.close(fd)
    deadline = initial
    prior = None
    status = "supervisor_error"
    try:
        while True:
            now = time.monotonic_ns()
            if now >= deadline:
                status = "expired"
                break
            if select.select([inbox], [], [], min(TICK, (deadline-now)/1e9))[0]:
                try:
                    update = _recv(inbox)
                except (EOFError, ConnectionError):
                    status = "abandoned"
                    break
                if update is None:
                    status = "cancelled"
                    break
                if type(update) is not int or update <= 0:
                    raise WorkerError("invalid deadline")
                deadline = update
                continue
            pid, w = os.waitpid(proc.pid, os.WNOHANG)
            if pid:
                prior = os.waitstatus_to_exitcode(w)
                status = "finished"
                break
    finally:
        receipt = _drain(proc.pid, status, time.monotonic_ns(), prior)
        proc.returncode = receipt.exit_code
    _send(outbox, receipt.__dict__)


def run_local_worker(argv, deadline, *, env, cwd, pass_fds=(), stdin_fd=None, stdout_fd=None):
    """Run one trusted absolute argv with the Session's dynamic deadline getter.

    The operator must supply the worker identity/sandbox and minimum environment;
    do not send credentials through argv. No shell, implicit parent environment,
    or model output is forwarded implicitly. Explicit directional pipes can
    connect the admitted participant protocol. The returned receipt proves LOCAL drain only.
    """
    if (not sys.platform.startswith("linux") or not argv or not os.path.isabs(argv[0])
            or not os.path.isabs(cwd) or not isinstance(env, dict)
            or any(type(i) is not int or i <= 2 for i in pass_fds)):
        raise WorkerError("invalid trusted worker launch")
    stdio = tuple(i for i in (stdin_fd, stdout_fd) if i is not None)
    for i, mode in ((stdin_fd, os.O_RDONLY), (stdout_fd, os.O_WRONLY)):
        if i is not None and (type(i) is not int or i <= 2 or not stat.S_ISFIFO(os.fstat(i).st_mode)
                              or os.readlink(f"/proc/self/fd/{i}") != f"pipe:[{os.fstat(i).st_ino}]"
                              or fcntl.fcntl(i, fcntl.F_GETFL) & os.O_ACCMODE != mode):
            raise WorkerError("expected anonymous directional participant protocol pipe")
    if len(set(stdio + tuple(pass_fds))) != len(stdio) + len(pass_fds):
        raise WorkerError("inherited descriptors must be distinct")
    initial = deadline()
    if type(initial) is not int or initial <= 0:
        raise WorkerError("active absolute evaluator deadline required")
    read_ctl, write_ctl = os.pipe()
    read_report, write_report = os.pipe()
    try:
        guard = subprocess.Popen([sys.executable, "-I", str(Path(__file__).resolve()),
                                  str(read_ctl), str(write_report), str(initial), ",".join(map(str, pass_fds)),
                                  str(stdin_fd or -1), str(stdout_fd or -1), *argv],
                                 cwd=cwd, env=env, close_fds=True, pass_fds=(read_ctl, write_report, *pass_fds, *stdio),
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL)
        os.close(read_ctl); read_ctl = -1
        os.close(write_report); write_report = -1
        sent = initial
        try:
            while True:
                if select.select([read_report], [], [], TICK)[0]:
                    try:
                        receipt = Receipt(**_recv(read_report))
                    except (EOFError, ValueError, TypeError, ConnectionError):
                        raise WorkerError("supervisor ended without a drain receipt") from None
                    if guard.wait(timeout=3) != 0:
                        raise WorkerError("supervisor failed")
                    return receipt
                update = deadline()
                # Completed/invalid sessions keep their LAST bound; None never
                # extends a worker. The evaluator can shorten or extend the
                # first-signal handoff only by returning its actual clock.
                if time.monotonic_ns() > sent + 3_000_000_000:
                    raise WorkerError("local worker did not confirm drain within bound")
                if update is not None and update != sent:
                    if type(update) is not int or update <= 0:
                        raise WorkerError("invalid evaluator deadline")
                    try:
                        _send(write_ctl, update)
                    except (BrokenPipeError, ConnectionResetError):
                        continue
                    sent = update
        finally:
            os.close(write_ctl); write_ctl = -1  # EOF cancels even after parent failure.
            if guard.poll() is None:
                try:
                    guard.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    raise WorkerError("local worker drain unconfirmed; reject run") from None

    finally:
        for fd in (read_ctl, write_ctl, read_report, write_report):
            if fd >= 0:
                os.close(fd)


def drive_local_stage(argv, deadline, *, env, cwd, pass_fds=(), stdin_fd=None, stdout_fd=None):
    """Adapter for a local-only PrivateHost.drive; raises only after confirmed drain."""
    from .hosted_task import StageExpired
    result = run_local_worker(argv, deadline, env=env, cwd=cwd, pass_fds=pass_fds,
                              stdin_fd=stdin_fd, stdout_fd=stdout_fd)
    if result.status in ("expired", "expired_before_spawn"):
        raise StageExpired(result.observed_ns)
    if result.status != "finished" or result.exit_code != 0:
        raise WorkerError("isolated worker did not finish cleanly")
    return result


if __name__ == "__main__":
    if len(sys.argv) < 8:
        sys.exit(2)
    _guardian(int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]),
              tuple(int(i) for i in sys.argv[4].split(",") if i), sys.argv[7:], int(sys.argv[5]), int(sys.argv[6]))
