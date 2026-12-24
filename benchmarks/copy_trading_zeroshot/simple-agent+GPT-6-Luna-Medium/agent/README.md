# Simple agent via Codex OAuth or OpenAI API key

The Luna, Terra, Sol and Astra Simple entries share this transport. The Python reference agent
in `tasks/copy_trading_zeroshot/agent/` owns the parent/specialist loop, prompts and
sample-bound MCP tools. Pi's pinned `pi-ai` package sends those exact
Responses payloads through its `openai-codex` provider; this is not the full Pi
agent session used by the separate Pi arm.

## Harbor direct model connection

For native Harbor, build the Simple Agent layer once and reuse it for the entire cohort.
The existing Pi `openai-codex` subscription credential is copied privately at runtime into
`/home/agent/.pi/agent/auth.json` (mode 0600); it is neither built into the image nor sent
through the task MCP service. The pinned SDK makes requests directly to the original
Codex Responses endpoint from the Agent container, using its native authentication.
The model connection is the benchmark arm's responsibility. The separate MCP container
provides benchmark data and evaluates submissions only. Provider usage is recorded from
actual SDK stream events in the Agent's local, collected `/tmp/memebench-provider.jsonl`.
The Modeling arm reuses this transport and retains its one continuous Agent context.

The runtime credential is available to the native Harness as on a normal local account;
run only trusted benchmark code and use a private, disposable credential copy.

## Install and sign in

From the repository root, use a Python environment with the Copy Trading
[task dependencies](../../../../tasks/copy_trading_zeroshot/agent/requirements-mcp.txt) and
Node.js 22.19 or newer:

```sh
python -m pip install -r tasks/copy_trading_zeroshot/agent/requirements-mcp.txt pyarrow
npm ci
npm exec --prefix benchmarks/copy_trading_zeroshot -- pi
```

In Pi, choose `/login` → `openai-codex` and sign in to your own ChatGPT account.
Pi owns and refreshes its OAuth credentials in `~/.pi/agent/auth.json` by default;
`PI_CODING_AGENT_DIR` selects a different Pi profile directory. Use the same
profile for login and the benchmark. A login made only in Codex's `CODEX_HOME`
is a separate credential store. Keep credentials outside the checkout.

The default is Pi OAuth through the Codex subscription route. An inherited
`OPENAI_API_KEY` leaves that choice unchanged. Provider availability and plan
limits apply to the exact requested model; failed requests keep their selected
model and billing route.

### Explicit API-key mode

For a separately labelled, paid OpenAI API run, set
`MEMEBENCH_SIMPLE_AUTH=api-key` and supply `OPENAI_API_KEY` through your environment
or a notebook Secret. The same launch command then uses the official
`https://api.openai.com/v1/responses` endpoint through pinned pi-ai, preserving
the exact model ID, medium effort, prompts, tools, and Simple role loop.
Neither route sets an output-token limit. See the [shared deadline and MCP contract](../../../../tasks/copy_trading_zeroshot/agent/README.md#transport-and-deadline). Keep API-key and subscription results separate. Each adapter
receipt identifies `auth_mode=api_key` or `subscription_oauth`.

`MEMEBENCH_SIMPLE_AUTH=oauth` explicitly chooses the default subscription mode.
API mode checks the exact ID and medium support in the pinned provider catalog;
provider rejection stays an error, with no alternate model, endpoint or retry.
The API key is passed only to the trusted transport subprocess after removal
from the environment inherited by evidence MCP. It is never included in the
job payload, model content or receipts. This adapter does not load personal Pi
plugins, MCP servers or model overrides.

Luna, Sol and Astra 6.2 are available in the pinned Responses catalog. The
Terra 6.1 and Astra 6.3 entries are subscription-only; they request the exact
model ID on the Codex route, even if the pinned catalog predates the rollout. Offline tests cover
the actual transport and adapter with synthetic credentials and mocked HTTP.
Account access, server acceptance and live billing remain unverified.

Example environment setup (use your secret store rather than a committed key):

```sh
export MEMEBENCH_SIMPLE_AUTH=api-key
# Populate OPENAI_API_KEY securely, then use the normal arm/run.sh command.
```

## Run

Choose an arm, point at your downloaded canonical dataset, and preview:

```sh
export PYTHON=/path/to/your/python
arm=benchmarks/copy_trading_zeroshot/simple-agent+GPT-6-Luna-Medium
# Alternatives: benchmarks/copy_trading_zeroshot/simple-agent+GPT-6.1-Terra-Medium
#               benchmarks/copy_trading_zeroshot/simple-agent+GPT-6.2-Sol-Medium
#               benchmarks/copy_trading_zeroshot/simple-agent+GPT-6.3-Astra-Medium
"$arm/run.sh" --dataset /path/to/dataset --seed 42 --count 200 --paper-only --preview
```

To perform inference, use the same command without `--preview`:

```sh
"$arm/run.sh" --dataset /path/to/dataset --seed 42 --count 200 --paper-only \
  --case-timeout 300 > "$arm/decisions.jsonl"
```

`PYTHON` defaults to `python3`; `NODE` defaults to `node`. Python and Node resolve
from your environment, and all source imports resolve relative to this checkout.
All Simple arms request `medium` reasoning. `--offset 50` resumes at item 51 of the
same 200-item queue: keep the dataset version, seed, count and filter unchanged.
Use a separate local output file when resuming, so shell redirection preserves
previous decisions. `--adapter PATH` explicitly selects your own adapter instead.
`--help` and `--preview` use no credentials or model calls.

The existing Boolean `profit_vs_not_v1` protocol is preserved. The launcher
exports that prediction as `follow` for the historical economic replay; this
adapter does not opt into the separate three-class protocol. Each case reports
answered/error/timeout plus measured token usage when present. A timeout is an
economic skip; an error remains an error to investigate and rerun. Missing usage
stays missing rather than becoming zero. Detailed decisions and usage files are
ignored by Git.

### Tool schemas and feedback

Tool arguments are checked against the installed MCP schema. Each rejected
call gets a structured error under its own call ID. A specialist or coordinator
can correct it without a host retry quota or a requirement to use that same
tool again. Unregistered tools and invalid call IDs remain protocol errors.

For a separately labelled GPT Simple run, `--strict-tool-arguments` also
advertises strict function schemas to the provider. Every property is required
on the wire. A null value for an originally optional field is omitted before
host validation, preserving the MCP default. Required fields stay non-nullable.
The launcher tags each preview/result row and checks the adapter's acknowledgment.
No matter which provider schema is used, the host validates original types,
dependencies, the sample and the decision-time cutoff. A provider rejection
does not trigger a silent switch to another schema, model or payment method.

### Local operational traces

The trusted launcher may supply `local_trace: {path, item, sample_id}` in a
one-case job. Simple writes bounded JSONL under the ignored
`processing/runtime/simple-agent-local-traces/run-…/00001.jsonl`, using
owner-only directories and mode 0600 files, with exclusive creation. Existing
trace files are preserved. Tracing does not change prompts, requests, budgets,
acceptance or timeout scoring.

Events identify role/tool, declared argument schema keys and observed types,
expected limits, dispatch, page status, parent decision and usage. They exclude
argument values, unknown key strings, model prose, tool rows, credentials and
exception text. `tool_arguments_rejected` distinguishes correctable requests
from a lost MCP call (`actual_mcp_timeout`) or an expired case
(`full_case_timeout`). The launcher's case index supplies final status
when a supervisor kill prevents adapter shutdown.
A trace is limited to 512 events / 256 KiB; a `trace_limit` event marks truncation.
