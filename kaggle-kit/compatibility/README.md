# Copy Trading V2: local Kaggle SDK compatibility

This operator check runs one real `kaggle_benchmarks` 0.6.3 `Task.run()` with its
`InMemoryClient`. It uses upstream `MockedChat` and locally generated Arrow
fixtures. It exercises the exported V2 Session and MCP calls: one fit, 200
ordered decisions, one shared 300-second live deadline, and zero child runs.
It then uses the **official** Kaggle serializer to write one `.run.json` and
reconciles it with the separate host ledger. It is not a hosted acceptance,
provider test, isolated scorer test, hard-watchdog test, or benchmark result.

The wheel source is [PyPI release 0.6.3](https://pypi.org/project/kaggle-benchmarks/0.6.3/),
SHA-256 `afd24c5972a6a641fb04e63b5edd69ecb7d24e01d5e35cc76f8b1226e41c2f59`.
The exact Apache-2.0 [MockedChat test helper at v0.6.3](https://github.com/Kaggle/kaggle-benchmarks/blob/v0.6.3/tests/mocks.py)
is included byte-for-byte (Git blob `83f55992436fa45d8f408411c5fd55a852a4f49e`);
the wheel does not contain upstream tests. Keep its copyright and licensing
notice. The wheel-only lock is for **Linux ARM64 and CPython 3.12**; validate
and lock separately on other platforms. Use an isolated project environment,
not the global interpreter. The SDK dependency closure includes its upstream
notebook/console dependencies; no browser or provider setup is necessary.

From the formal MEMEBench checkout, with a local CPython 3.12 interpreter:

```sh
repo=$PWD
kit=$repo/kaggle-kit/compatibility
work=$repo/processing/copy-trading-v2-sdk-compat
umask 077
mkdir -p "$work/empty-home" "$work/cache"
(cd "$kit" && sha256sum -c SHA256SUMS)
uv --no-config venv --no-project --no-python-downloads --python /path/to/python3.12 "$work/.venv"
UV_CACHE_DIR="$work/cache" uv --no-config pip sync --python "$work/.venv/bin/python" \
  --no-python-downloads --default-index https://pypi.org/simple --only-binary :all: \
  --require-hashes "$kit/requirements-linux-aarch64-py312.lock"
uv --no-config pip check --python "$work/.venv/bin/python"
```

Then use an **already verified official source pack**, built from the exact
Git revision by `python kaggle-kit/build_v2_source.py ...`. Independently pin
the approved source pack SHA and release commit. The probe verifies the whole
pack and every source member before importing; it never opens real data.

```sh
env -i PATH=/usr/bin:/bin HOME="$work/empty-home" BENCHMARK_MODE=TESTING \
  PYTHON_DOTENV_DISABLED=1 TZ=UTC "$work/.venv/bin/python" -I -B \
  "$kit/check_copy_trading_v2.py" \
  --source-pack /absolute/path/to/approved-copy-trading-v2-source.tar \
  --source-pack-sha256 "$APPROVED_PACK_SHA256" --expected-commit "$APPROVED_COMMIT" \
  --output-dir "$work/new-fixture-run"
```

Use a fresh owner-private output directory each time. It contains the
`verification.json`, exactly one `*.run.json`, a synthetic roster, and
`session/hosted-evidence.json` (raw/evidence files mode 0600). Separate the
SDK's process-local `pyRunId` from any future real hosted run ID. The local
check refuses DNS, TCP/UDP sockets and child processes inside its Python
process; it accounts for a harmless upstream import-time IPv6 capability
probe denied by that guard, not a network call. This diagnostic guard is not
a substitute for a sandbox around an untrusted model or worker.

`synthetic_cases.py` also exposes `fixture()` and `FakeEvaluation` for other
owner-only integration fixtures. Import those and `official_v063_mocks.py`
with the reviewed V2 package on `sys.path`; do not import the acceptance CLI
into an integration process that needs to launch supervised workers.
