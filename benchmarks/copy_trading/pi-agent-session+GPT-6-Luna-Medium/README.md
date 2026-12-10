# Pi Agent Session · GPT-6 Luna · Medium

The agent is [adapter.mjs](adapter.mjs). It creates four real Pi SDK sessions: a coordinator and one specialist each for coin, wallet and timing. The coordinator calls `delegate_specialists` once, weighs their judgments and cited facts, and returns a Boolean. Each specialist sees only its role's decision-time observation and canonical MCP tools. [relay.py](relay.py) reuses the task's MCP and evidence validation; it does not implement a second tool catalog.

From the repository root, using the project's Python environment and Node.js 22.19+:

```sh
npm ci --prefix benchmarks/copy_trading
arm='benchmarks/copy_trading/pi-agent-session+GPT-6-Luna-Medium'
python -m pip install -r tasks/copy_trading/agent/requirements-mcp.txt
PYTHON="$(command -v python)" node "$arm/adapter.mjs" --self-test
```

The self-test uses Pi's real session and tool loop against the repository's synthetic MCP case; only the provider stream is scripted. It requires neither credentials nor a dataset. Expected: four sessions, three verified specialists and zero model requests.

For a real run, install the project's dataset dependencies, supply the Copy Trading dataset and use your own **Pi** login for the `openai-codex` provider (via Pi's `/login`). The account must have access to `gpt-6-luna`; the adapter requires that exact model in the installed Pi catalog. Set `PYTHON` to the same interpreter used for the MCP and dataset packages.

```sh
PYTHON="$(command -v python)" "$arm/run.sh" --dataset "$DATASET" --seed 42 --count 1 --preview
PYTHON="$(command -v python)" "$arm/run.sh" --dataset "$DATASET" --seed 42 --count 1
```

The adapter reports aggregate token counts with request coverage. At the 13-minute case deadline it reports `status: timeout` and skips the trade.

The first command prints sample IDs. The second makes live model requests. For longer queues, keep the selection, seed and count fixed and set `--offset N` to skip the first N items.

**Historical scope.** [result.json](result.json) contains the frozen Batch01 statistics, not results produced by this entry point. Batch01 gave each Pi session four additional tools (read, write, edit, bash) inside a separate Linux sandbox. The portable entry point keeps Pi's native read/write/edit with private per-session, memory-backed text files (relative names; 16 files, 128 KiB each). It excludes shell, web fetch/search, host files, extensions and skills. The self-test checks read/edit/write, path rejection and cross-session isolation. It keeps the coordinator/specialists, bound MCP data and medium reasoning. Use reruns as new measurements, not an exact reproduction of the archived scores.
