"""One real Kaggle SDK task, official response fixture, no models/data/network."""
import argparse
import asyncio
import tarfile
import importlib.metadata as metadata
import json
import os
import re
from pathlib import Path, PurePosixPath
import socket
import stat
import sys
from hashlib import sha256

BLOCKED = []
PHASE = "import"

def offline(event, args):
    if (event in {"socket.connect", "socket.sendto", "socket.getaddrinfo", "socket.gethostbyname",
                  "socket.gethostbyaddr", "subprocess.Popen", "os.system", "os.posix_spawn"}
            or (event == "socket.__new__" and args[1] not in (socket.AF_UNIX,))):
        frame = sys._getframe(1)
        stack = []
        for _ in range(5):
            if frame is None:
                break
            stack.append(f"{frame.f_globals.get('__name__')}.{frame.f_code.co_name}")
            frame = frame.f_back
        detail = (Path(args[0]).name if event == "subprocess.Popen" and isinstance(args[0], str)
                  else int(args[1]) if event == "socket.__new__" else None)
        BLOCKED.append((PHASE, event, detail, tuple(stack)))
        raise PermissionError(f"offline acceptance blocked {event}")

HERE = Path(__file__).resolve().parent
SDK = "0.6.3"
MOCKS_SHA = "52c3c6241d61c7443e0902489ae47ee2568194fb45e7176833e309e97de1ed34"
HEX = re.compile(r"[a-f0-9]+\Z")


def hex_pin(value, length):
    return len(value) == length and HEX.fullmatch(value) is not None


def verified_source(pack, expected_sha, expected_commit, target):
    # A pack is a trusted, operator-reviewed artifact, never participant input.
    if not hex_pin(expected_sha, 64) or not hex_pin(expected_commit, 40):
        raise ValueError("supply exact source pack and Git SHA pins")
    with pack.open("rb") as stream:
        checksum = sha256()
        size = 0
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            checksum.update(chunk)
            size += len(chunk)
            if size > 16 * (1 << 20):
                raise ValueError("source package exceeds the local compatibility bound")
        if checksum.hexdigest() != expected_sha:
            raise ValueError("source package SHA-256 disagrees with the approved release")
        stream.seek(0)
        with tarfile.open(fileobj=stream, mode="r:") as archive:
            members = archive.getmembers()
            if not 1 < len(members) <= 256 or len({m.name for m in members}) != len(members):
                raise ValueError("source package contains duplicate or too many members")
            for member in members:
                path = PurePosixPath(member.name)
                if (not member.isfile() or member.size > (1 << 20) or path.is_absolute()
                        or ".." in path.parts or path.as_posix() != member.name):
                    raise ValueError("source package contains an unexpected archive member")
            sources = {member.name: archive.extractfile(member).read() for member in members}
    manifest = json.loads(sources.pop("MEMEBENCH-V2-SOURCE.json"))
    if (manifest["schema"] != "memebench-copy-trading-v2-source/1"
            or manifest["task"] != "copy-trading-v2" or manifest["git_commit"] != expected_commit
            or manifest["attached_data_count"] != 0 or manifest["auto_run"] is not False
            or manifest["default_enabled"] is not False or manifest["provider_host_admitted"] is not False):
        raise ValueError("source package is not the pinned, disabled, source-only V2 artifact")
    expected = manifest["source_sha256"]
    if sources.keys() != expected.keys() or any(sha256(data).hexdigest() != expected[name]
                                                for name, data in sources.items()):
        raise ValueError("source package member digest mismatch")
    target.mkdir(mode=0o700)
    for name, data in sources.items():
        path = target / name
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with path.open("xb") as member:
            member.write(data)
    return len(sources)


def options():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-pack", type=Path, required=True)
    parser.add_argument("--source-pack-sha256", required=True)
    parser.add_argument("--expected-commit", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    return parser.parse_args()


if __name__ != "__main__":
    raise SystemExit("run the compatibility check in a dedicated offline Python process")
if not sys.flags.isolated or not sys.dont_write_bytecode or sys.flags.optimize:
    raise SystemExit("run with Python -I -B, assertions on, and the documented empty environment")
if not (os.environ.get("BENCHMARK_MODE") == "TESTING" and os.environ.get("PYTHON_DOTENV_DISABLED") == "1"):
    raise SystemExit("enable TESTING and disable dotenv before importing the SDK")
# The parent runner also supplies env -i. Don't accept provider or startup
# configuration in this process, even if an operator forgets to clear it.
allowed_env = {"HOME", "PATH", "BENCHMARK_MODE", "PYTHON_DOTENV_DISABLED", "TZ", "LC_CTYPE"}
if os.environ.keys() - allowed_env:
    raise SystemExit("use the documented env -i invocation")
sys.addaudithook(offline)
os.umask(0o077)
args = options()
if not args.output_dir.is_absolute() or args.output_dir.is_symlink():
    raise SystemExit("provide a new absolute private output directory")
args.output_dir.mkdir(mode=0o700)
source_files = verified_source(args.source_pack, args.source_pack_sha256, args.expected_commit,
                               args.output_dir / "pinned-source")
if sha256((HERE / "official_v063_mocks.py").read_bytes()).hexdigest() != MOCKS_SHA:
    raise SystemExit("upstream Apache-2.0 MockedChat source hash disagrees with v0.6.3")
REQUIREMENTS = HERE / "requirements-linux-aarch64-py312.lock"
sys.path[:0] = [str(HERE), str(args.output_dir / "pinned-source")]

import kaggle_benchmarks as kbench
from kaggle_benchmarks import contexts
from kaggle_benchmarks.clients import InMemoryClient
from kaggle_benchmarks.kaggle.client import KaggleClient
from mcp.shared.memory import create_connected_server_and_client_session

from official_v063_mocks import MockedChat
from synthetic_cases import FakeEvaluation, fixture
from tasks.copy_trading_modeling.hosted_receipt import RAW_COMPLETED, audit, private_json
from tasks.copy_trading_modeling.hosted_task import PrivateHost, kaggle_ci_parent, make_kaggle_task
from tasks.copy_trading_modeling.intake import COUNT, LIVE_NS, parse_time
from tasks.copy_trading_modeling.session import Session


def main(out):
    global PHASE
    PHASE = "fixture"
    assert kbench.__version__ == metadata.version("kaggle_benchmarks") == SDK
    assert type(kbench.client) is InMemoryClient and not kbench.llms and not kbench.config.enable_caching
    roster_doc, roster_raw, roster, history = fixture()
    scorer = FakeEvaluation(roster)
    (out / "synthetic-roster.json").write_bytes(roster_raw)
    model = MockedChat.from_contents(["fit-in-memory", "live-in-memory"])
    stages, parent_ids, opened, deadlines = [], [], [], set()

    def open_session():
        session = Session(roster, history, scorer, out / "session")
        opened.append(session)
        return session

    async def phase_mcp(server, phase, ordinal, deadline):
        async with create_connected_server_and_client_session(server) as client:
            names = {tool.name for tool in (await client.list_tools()).tools}

            async def call(name, args=None):
                result = await client.call_tool(name, args or {})
                assert not result.isError
                return result.structuredContent["result"]

            if phase == "fit":
                assert ordinal is None and names == {"fit_history", "seal_fit"}
                observations = await call("fit_history", {"offset": 0})
                assert not observations["supervised_labels"] and len(observations["rows"]) == 1
                assert model.prompt("Synthetic fit: retain the fixed demonstration state.") == "fit-in-memory"
                await call("seal_fit", {"state": {"fixture_policy": "even-ordinal"}})
                return
            assert names == {"current_signal", "submit_follow"}
            packet = await call("current_signal")
            assert packet["state"] == {"fixture_policy": "even-ordinal"}
            assert packet["signal"]["ordinal"] == ordinal
            deadlines.add(deadline())
            if ordinal == 1:
                assert model.prompt("Synthetic live: confirm the fixed demonstration decision.") == "live-in-memory"
            await call("submit_follow", {"ordinal": ordinal, "follow": ordinal % 2 == 0})

    def parent():
        value = kaggle_ci_parent(contexts.get_current())
        parent_ids.append(value)
        return value

    def drive(llm, server, phase, ordinal, deadline):
        assert llm is model and scorer.score_reads == 0
        stages.append((phase, ordinal))
        asyncio.run(phase_mcp(server, phase, ordinal, deadline))

    task = make_kaggle_task(kbench, PrivateHost(parent, open_session, drive), retain_private_raw=True)
    assert kbench.client.registry == {"copy-trading-v2": task}
    run = task.run(model)
    assert len(opened) == len(parent_ids) == len(deadlines) == 1
    assert stages == [("fit", None), *(("live", i) for i in range(1, COUNT + 1))]
    assert not run.subruns and run.result == 100.0 and len(model.invocations) == 2
    assert scorer.score_reads == 1 and len(scorer.issued) == COUNT
    assert len(model.invocations[0][0]) == 1 and len(model.invocations[1][0]) == 3
    assert not list(out.rglob("*.run.json")), "InMemoryClient unexpectedly wrote a run"
    KaggleClient(out, use_cache=False).store_run(run)
    (raw_file,) = list(out.glob("*.run.json"))
    raw, raw_digest = private_json(raw_file, 32 * 1024 * 1024)
    ledger_file = out / "session/hosted-evidence.json"
    ledger, ledger_digest = private_json(ledger_file, 512 * 1024)
    assert raw["state"] == RAW_COMPLETED and raw["pyRunId"] == f"{task.name}-{run.id}"
    assert parent_ids == [{"field": "pyRunId", "value": raw["pyRunId"]}]
    assert raw["taskVersion"]["name"] == "copy-trading-v2" and not raw.get("subruns")
    assert parse_time(raw["startTime"]) <= parse_time(raw["endTime"])
    assert ledger["live_deadline_ns"] - ledger["live_start_ns"] == LIVE_NS
    assert next(iter(deadlines)) == ledger["live_deadline_ns"]
    assert len({case["state_sha256"] for case in ledger["cases"]}) == 1
    reconciled = audit(raw, ledger, roster_doc, roster.commitment)
    assert reconciled == {"cases": 200, "accepted": 200, "timed_out": 0, "not_issued": 0,
                          "single_parent_reconciled": True, "one_fit_state_reconciled": True,
                          "shared_live_seconds": 300, "complete_ledger": True}
    # urllib3 checks IPv6 availability at import using a local socket. Keep
    # that socket creation blocked and separately account for the denied probe.
    expected_probe = ("import", "socket.__new__", int(socket.AF_INET6))
    assert len(BLOCKED) <= 1 and all(
        entry[:3] == expected_probe and "urllib3.util.connection._has_ipv6" in entry[3]
        for entry in BLOCKED
    ), BLOCKED
    package_lock = REQUIREMENTS.read_bytes()
    outcome = {"sdk": kbench.__version__, "python": sys.version.split()[0],
               "lock_sha256": sha256(package_lock).hexdigest(),
               "fixture_only": True, "hosted_run": False, "provider_calls": 0,
               "network_connect_or_dns_attempts": 0, "blocked_ipv6_socket_creation_probes": len(BLOCKED),
               "source_commit": args.expected_commit, "source_pack_sha256": args.source_pack_sha256,
               "source_files_verified": source_files, "mock_prompts_in_same_chat": len(model.invocations),
               "parent_runs": len(parent_ids), "nested_runs": len(run.subruns),
               "pyRunId": raw["pyRunId"], "raw_file": raw_file.name,
               "raw_sha256": raw_digest, "ledger_sha256": ledger_digest,
               "raw_file_mode": format(stat.S_IMODE(raw_file.stat().st_mode), '04o'),
               "ledger_file_mode": format(stat.S_IMODE(ledger_file.stat().st_mode), '04o'),
               "roster_sha256": roster.commitment, "startTime": raw["startTime"], "endTime": raw["endTime"],
               "state": raw["state"], **reconciled}
    proof = json.dumps(outcome, sort_keys=True, indent=2) + "\n"
    (out / "verification.json").write_text(proof)
    print(proof, end="")


main(args.output_dir)
