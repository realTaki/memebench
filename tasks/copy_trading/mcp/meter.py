"""Per-case MCP counts. Only the launcher and trusted role servers see this file."""
import os
import stat
from pathlib import Path

from ..agent.contract import ROLE_TOOLS


# A single append per event across concurrent processes, including reconnects.
# Never record request arguments, unregistered strings, or response contents.
_ROLES = {role: b"@" + role.encode() for role in ROLE_TOOLS}
_NAMES = {name: name.encode() for names in ROLE_TOOLS.values() for name in names}
_UNKNOWN = b"?"
_UNAVAILABLE = {"mcp_tool_calls": None, "mcp_distinct_tools": None}


def _private_file(path):
    # A replaced file (including a FIFO) must not block the supervisor or
    # redirect a write outside its private case directory.
    try:
        info = path.lstat()
    except OSError:
        return False
    return (path.name == "mcp.calls" and stat.S_ISREG(info.st_mode)
            and info.st_nlink == 1 and not info.st_mode & 0o077)


def prepare_meter(case_dir, binding):
    """Provision a fresh meter inside the same private directory as mcp.json."""
    path = case_dir / "mcp.calls"
    try:
        with path.open("xb") as f:
            path.chmod(0o600)
            f.write(binding.encode() + b"\n")
    except OSError:
        return None
    return path


def recorder(path: Path, binding, role):
    """Bind the observer to the supervisor's file, never to client input."""
    header = binding.encode() + b"\n"
    flags = os.O_RDWR | os.O_APPEND | os.O_NOFOLLOW | os.O_NONBLOCK

    def append(record):
        if not _private_file(path):
            return
        try:
            fd = os.open(path, flags)
            try:
                if os.read(fd, len(header)) != header:
                    return
                data = record + b"\n"
                if os.write(fd, data) != len(data):
                    raise OSError("Incomplete meter record")
            finally:
                os.close(fd)
        except OSError:
            # A lost event invalidates the whole case, not its decision.
            try:
                if _private_file(path):
                    with path.open("rb") as f:
                        if f.read(len(header)) == header:
                            path.unlink()
            except OSError:
                pass

    append(_ROLES[role])
    return lambda name: append(_NAMES.get(name, _UNKNOWN))


def read_meter(path, binding):
    """Require all server startup markers, not tool use. Zero calls differs from missing telemetry."""
    if path is None or not _private_file(path):
        return _UNAVAILABLE.copy()
    try:
        with path.open("rb") as f:
            raw = f.read(65_537)
    except OSError:
        return _UNAVAILABLE.copy()
    if len(raw) > 65_536 or not raw.endswith(b"\n"):
        return _UNAVAILABLE.copy()
    header, *events = raw[:-1].split(b"\n")
    markers = set(_ROLES.values())
    if header != binding.encode() or not markers.issubset(events):
        return _UNAVAILABLE.copy()
    calls = [e for e in events if e not in markers]
    if set(calls) - set(_NAMES.values()) - {_UNKNOWN}:
        return _UNAVAILABLE.copy()
    return {"mcp_tool_calls": len(calls), "mcp_distinct_tools": len(set(calls) - {_UNKNOWN})}
