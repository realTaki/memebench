# Pi Agent Session · GPT-6 Luna · Medium

The agent is [adapter.mjs](adapter.mjs). It creates four real Pi SDK sessions: a coordinator and one specialist each for coin, wallet and timing. The coordinator calls `delegate_specialists` once, weighs their judgments and cited facts, and returns a Boolean. Each specialist sees only its role's decision-time observation and canonical MCP tools. [relay.py](relay.py) reuses the task's MCP and evidence validation; it does not implement a second tool catalog.

See [specialist citations](REPORT_PROTOCOL.md) for the report protocol and historical reproduction boundary.

From the repository root, using the project's Python environment and Node.js 22.19+:

```sh
npm ci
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

## Authentication

The default is `MEMEBENCH_PI_AUTH_MODE=oauth`: use the official Pi `openai-codex` login described above. An `OPENAI_API_KEY` present in the environment does not select paid API usage.

For the OpenAI API, explicitly select `api-key` and inject `OPENAI_API_KEY` in the process environment. For example, in Kaggle, with a Secret named `OPENAI_API_KEY` enabled for the notebook:

```python
import os
from kaggle_secrets import UserSecretsClient
os.environ["OPENAI_API_KEY"] = UserSecretsClient().get_secret("OPENAI_API_KEY")
os.environ["MEMEBENCH_PI_AUTH_MODE"] = "api-key"
```

Then use the same `run.sh` command. This mode uses Pi's official `openai` provider and Responses transport at `https://api.openai.com/v1`, with the arm's exact model and reasoning level. API access to that exact model must be separately available to the key: a catalog entry establishes packaging support, not account entitlement. Missing model/effort/key and provider errors stop the case; there is no alias substitution or automatic switch between API and subscription. API runs are billed separately from a ChatGPT subscription.

The adapter emits `auth_mode: api_key` or `subscription_oauth`. Keep different authentication treatments in separate run outputs. The Step-5 arm continues using its own StepFun provider and `STEP5_API_KEY`, independent of this GPT selector.

API keys stay in the trusted provider runtime, are removed from the MCP relay environment, and are not placed in the memory-backed scratch. Sessions load only the bound MCP tools and native scratch read/write/edit; personal extensions, skills, prompts, context files, shell and web tools remain excluded. OAuth reads the official Pi login store; API mode uses an in-memory credential store instead. Preserve local detailed logs separately from shareable results, and keep secrets out of notebooks, output files and commits.

The adapter reports aggregate token counts with request coverage. At the 13-minute case deadline it reports `status: timeout` and skips the trade.

The first command prints sample IDs. The second makes live model requests. For longer queues, keep the selection, seed and count fixed and set `--offset N` to skip the first N items.

**Historical scope.** The [Batch01 archive](../../README.md#batch01-archive) preserves the earlier Pi run. Batch01 gave each Pi session four additional tools (read, write, edit, bash) inside a separate Linux sandbox. The portable entry point keeps Pi's native read/write/edit with private per-session, memory-backed text files (relative names; 16 files, 128 KiB each). It excludes shell, web fetch/search, host files, extensions and skills. The self-test checks read/edit/write, path rejection and cross-session isolation. It keeps the coordinator/specialists, bound MCP data and medium reasoning. Use reruns as new measurements, not an exact reproduction of the archived scores.


### MCP relay scheduling

For the OpenAI-backed Pi runs, Coin, Wallet and Timing now have independent
relay queues. Calls within one role still execute in order; responses are
matched to the originating role and request. The role-scoped MCP sessions,
data cutoff, prompts and 300-second case deadline are unchanged.
Set `MEMEBENCH_PI_MCP_RELAY=serial` to reproduce the shared queue used by
earlier runs. Step-5 retains its serial relay and failure handling.
Record the relay mode alongside the commit when comparing runs under the
same deadline; parallel relay is not a guarantee of higher throughput.

### Step-5 Responses

The Step-5 coordinator and specialists use the same Pi adapter. Requests omit
an explicit output-token ceiling. Provider limits and the case deadline still
apply.

Invalid candlestick parameters return a correction hint, not an
observation or citable evidence. An actual unavailable page remains distinct.
