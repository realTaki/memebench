"""Opt-in Linux isolation for a trusted V2 host driver, never a participant tool."""

from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
import fcntl
from hashlib import sha256
import hmac
import os
from pathlib import Path
import platform
import stat
import subprocess
from threading import RLock

from .intake import COUNT, DIGEST, require
from .session import Session


BWRAP = "/usr/bin/bwrap"
SCRIPT_LIMIT = 1024 * 1024
ARCH = {"aarch64": ("aarch64-linux-gnu", "/lib/ld-linux-aarch64.so.1"),
        "x86_64": ("x86_64-linux-gnu", "/lib64/ld-linux-x86-64.so.2")}
ROLES = ("labels", "score_credential", "score_artifact")
ROLE_LIMITS = {"labels": 16 * 1024 * 1024, "score_credential": 16 * 1024, "score_artifact": 4 * 1024 * 1024}
WORKER_ENTRY = "import os, runpy; os.umask(0o077); runpy.run_path('/runtime/worker.py', run_name='__main__')"

# Linux uapi/linux/fcntl.h plus asm-generic/fcntl.h. Some supported Python
# builds do not export the constants. Limit use to the Linux ABIs in ARCH.
F_ADD_SEALS = getattr(fcntl, "F_ADD_SEALS", 1033)
F_GET_SEALS = getattr(fcntl, "F_GET_SEALS", 1034)
SEALED = 0x01 | 0x02 | 0x04 | 0x08


@dataclass(frozen=True)
class ApprovedScript:
    path: Path
    digest: str


@dataclass(frozen=True)
class ScorerFiles:
    """Owner-only frozen snapshots; paths are never MCP arguments or worker input."""

    labels: Path
    score_credential: Path | None
    score_artifact: Path


@contextmanager
def owner_file(path):
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        meta = os.fstat(fd)
        require(stat.S_ISREG(meta.st_mode) and meta.st_uid == os.geteuid()
                and meta.st_nlink == 1 and not meta.st_mode & 0o077,
                "expected a private owner-only regular input")
        yield fd, meta
    finally:
        os.close(fd)


@contextmanager
def sealed_data(raw):
    frozen = os.memfd_create("memebench-v2-sealed", os.MFD_ALLOW_SEALING | os.MFD_CLOEXEC)
    try:
        with os.fdopen(os.dup(frozen), "wb") as stream:
            stream.write(raw)
        fcntl.fcntl(frozen, F_ADD_SEALS, SEALED)
        require(fcntl.fcntl(frozen, F_GET_SEALS) & SEALED == SEALED, "worker bytes were not frozen")
        require(hmac.compare_digest(sha256(os.pread(frozen, len(raw), 0)).digest(), sha256(raw).digest()),
                "sealed input readback mismatch")
        os.lseek(frozen, 0, os.SEEK_SET)
        yield frozen
    finally:
        os.close(frozen)


@contextmanager
def approved_script(script):
    require(type(script) is ApprovedScript and type(script.digest) is str
            and DIGEST.fullmatch(script.digest), "missing owner-pinned worker source")
    with owner_file(script.path) as (fd, _):
        with os.fdopen(os.dup(fd), "rb") as stream:
            raw = stream.read(SCRIPT_LIMIT + 1)
    require(0 < len(raw) <= SCRIPT_LIMIT and hmac.compare_digest(sha256(raw).hexdigest(), script.digest),
            "worker source pin mismatch")
    with sealed_data(raw) as fd:
        yield fd


def snapshot_private_input(fd, before, role):
    """Take a bounded stable byte snapshot; never give scorer a live host inode."""
    limit = ROLE_LIMITS[role]
    require(before.st_size <= limit, "private scorer input exceeds its role bound")
    with os.fdopen(os.dup(fd), "rb") as stream:
        raw = stream.read(limit + 1)
    after = os.fstat(fd)
    fingerprint = lambda m: (m.st_dev, m.st_ino, m.st_mode, m.st_uid, m.st_nlink,
                             m.st_size, m.st_ctime_ns, m.st_mtime_ns)
    require(fingerprint(before) == fingerprint(after) and len(raw) == before.st_size,
            "private scorer input changed during snapshot")
    return raw


def bootstrap(python_version):
    require(platform.system() == "Linux" and platform.machine() in ARCH
            and type(python_version) is tuple and len(python_version) == 2
            and python_version[0] == 3 and type(python_version[1]) is int
            and 11 <= python_version[1] <= 99, "unsupported fixed Linux runtime")
    triple, loader = ARCH[platform.machine()]
    version = ".".join(str(x) for x in python_version)
    system_python, std = f"/usr/bin/python{version}", f"/usr/lib/python{version}"
    libraries = f"/usr/lib/{triple}"
    # Keep the system runtime readable; never mount the host's /usr tree, home,
    # checkout, private configuration, /proc, /sys, or any network sockets.
    return [BWRAP, "--unshare-all", "--unshare-user", "--disable-userns", "--assert-userns-disabled", "--as-pid-1",
            "--cap-drop", "ALL", "--die-with-parent", "--new-session", "--clearenv",
            "--ro-bind", system_python, "/runtime/python", "--ro-bind", std, std,
            "--ro-bind", libraries, libraries, "--ro-bind", loader, loader,
            "--symlink", "../usr/lib/" + triple, "/lib/" + triple,
            "--dev", "/dev", "--tmpfs", "/work", "--chdir", "/work"]


class LinuxScorerBoundary:
    """One actual Session, one fresh participant namespace per fit/live scope.

    The host driver owns protocol, deadlines and worker cancellation. It must
    consume the pipes and reap the child before proceeding. No direct Python
    object, ambient environment, or host path is given to the participant.
    """

    def __init__(self, session, participant, scorer, files, *, python_version):
        require(type(session) is Session and type(files) is ScorerFiles, "expected a trusted V2 host")
        self._session, self._participant, self._scorer, self._files = session, participant, scorer, files
        self._bootstrap = bootstrap(python_version)
        self._lock, self._child = RLock(), None
        self._stages, self._failed, self._scorer_started = 0, False, False

    @contextmanager
    def _command(self, program, *, decisions=None):
        with ExitStack() as stack:
            fd = stack.enter_context(approved_script(program))
            # 0.11.x bind-fd requires a named inode, not an anonymous memfd.
            # Copy bounded sealed inputs from the fd into sandbox-private tmpfs.
            bindings = ["--ro-bind-data", str(fd), "/runtime/worker.py"]
            fds, identities = [fd], set()
            if decisions is not None:
                for role in ROLES:
                    path = getattr(self._files, role)
                    if role == "score_credential" and path is None:
                        continue
                    item, meta = stack.enter_context(owner_file(path))
                    record = (meta.st_dev, meta.st_ino)
                    require(record not in identities, "protected roles require distinct inputs")
                    identities.add(record)
                    frozen = stack.enter_context(sealed_data(snapshot_private_input(item, meta, role)))
                    fds.append(frozen)
                    bindings.extend(("--ro-bind-data", str(frozen), f"/scorer/{role}"))
                ledger = stack.enter_context(sealed_data(decisions))
                fds.append(ledger)
                bindings.extend(("--ro-bind-data", str(ledger), "/scorer/decisions"))
            yield ([*self._bootstrap, *bindings, "--remount-ro", "/", "--",
                    "/runtime/python", "-I", "-S", "-B", "-c", WORKER_ENTRY], tuple(fds))

    def _require_fresh_participant(self):
        phase = ("fit", 1) if self._stages == 0 else ("live", self._stages)
        require(not self._failed and self._child is None and not self._scorer_started
                and self._stages <= COUNT and self._session.scope() == phase,
                "participant scope is active, duplicated or no longer admissible")

    def supervise_participant(self, *, stdin_fd, stdout_fd):
        """Production path: let the watchdog own the sandbox's whole child tree."""
        from .hosted_task import StageExpired
        from .watchdog import WorkerError, run_local_worker

        with self._lock:
            self._require_fresh_participant()
            self._child = object()
        accepted = False
        try:
            with self._command(self._participant) as (argv, fds):
                result = run_local_worker(argv, self._session.deadline, env={"LC_ALL": "C"}, cwd="/",
                                          pass_fds=fds, stdin_fd=stdin_fd, stdout_fd=stdout_fd)
            if result.status in ("expired", "expired_before_spawn"):
                raise StageExpired(result.observed_ns)
            # The worker is PID 1 of the new PID namespace. Its exit also
            # terminates remaining namespace processes; the external guardian
            # must then observe the ordinary, clean Bubblewrap process exit.
            if (result.status != "finished" or result.reaped != 1 or result.exit_code != 0
                    or result.killed != 0 or result.nonzero_descendants != 0):
                raise WorkerError("isolated participant did not drain cleanly: "
                                  f"{result.status}/{result.exit_code}/{result.reaped}/"
                                  f"{result.killed}/{result.nonzero_descendants}")
            accepted = True
            return result
        finally:
            with self._lock:
                self._child = None
                if not accepted:
                    self._failed = True
                    self._session.cancel()
                else:
                    self._stages += 1

    def launch_scorer(self):
        """Open protected file descriptors only after the trusted completion gate."""
        with self._lock:
            require(not self._failed and not self._scorer_started and self._child is None
                    and self._stages == COUNT + 1, "scorer requires all participant scopes to finish")
            decisions = self._session.verified_scorer_decisions()
            self._scorer_started = True
            with self._command(self._scorer, decisions=decisions) as (argv, fds):
                return subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                        stderr=subprocess.PIPE, close_fds=True, pass_fds=fds,
                                        env={"LC_ALL": "C"}, start_new_session=True)
