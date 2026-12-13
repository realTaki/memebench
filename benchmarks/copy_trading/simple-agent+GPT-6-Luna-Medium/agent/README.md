# Simple agent via Codex OAuth or OpenAI API key

The Luna, Sol and Astra Simple entries share this transport. The Python reference agent
in `tasks/copy_trading/agent/` owns the parent/specialist loop, prompts, evidence
limits and role-bound MCP tools. Pi's pinned `pi-ai` package sends those exact
Responses payloads through its `openai-codex` provider; this is not the full Pi
agent session used by the separate Pi arm.

## Install and sign in

From the repository root, use a Python environment with the Copy Trading
[task dependencies](../../../../tasks/copy_trading/agent/requirements-mcp.txt) and
Node.js 22.19 or newer:

```sh
python -m pip install -r tasks/copy_trading/agent/requirements-mcp.txt pyarrow
npm ci
npm exec --prefix benchmarks/copy_trading -- pi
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
This mode uses the reference runner's API-only 4,096-output-token cap per request;
keep these runs separate from subscription/historical results. Each adapter
receipt identifies `auth_mode=api_key` or `subscription_oauth`.

`MEMEBENCH_SIMPLE_AUTH=oauth` explicitly chooses the default subscription mode.
API mode checks the exact ID and medium support in the pinned provider catalog;
provider rejection stays an error, with no alternate model, endpoint or retry.
The API key is passed only to the trusted transport subprocess after removal
from the environment inherited by evidence MCP. It is never included in the
job payload, model content or receipts. This adapter does not load personal Pi
plugins, MCP servers or model overrides.

Luna, Sol and Astra 6.2 are available in the pinned Responses catalog. The
Astra 6.3 entry is subscription-only; it requests the exact 6.3 model on the
Codex route, even when the pinned client catalog predates the rollout. Offline tests cover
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
arm=benchmarks/copy_trading/simple-agent+GPT-6-Luna-Medium
# Alternatives: benchmarks/copy_trading/simple-agent+GPT-6.2-Sol-Medium
#               benchmarks/copy_trading/simple-agent+GPT-6.3-Astra-Medium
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
ignored by Git. See the [Batch01 archive](../../../README.md#batch01-archive) for historical summaries.

### Optional argument repair protocol

The default `fail-fast-v1` path includes [shared integer argument feedback](../../../../tasks/copy_trading/README.md#simple-agent-integer-arguments).
For a separately labelled run,
pass `--tool-argument-protocol retry-once-v1` through the arm's `run.sh`.
This lets each specialist correct one rejected argument batch. The host returns
a fixed error code, executes none of that batch, and charges every rejected
call against the existing call cap. The existing model-request and time limits
also apply. A second invalid batch, unauthorized tool, invalid call ID, mixed
message/call response or cap violation still stops the case. A corrected tool
call must return before the specialist may finalize.

This is a different benchmark protocol, recorded in every output row. Keep its
attempts separate from `fail-fast-v1` results; it does not revise past answers.

After a rejected argument call, finalization requires a valid successful call to that same tool. Evidence from a different tool does not satisfy correction.

For strict tool arguments, use `--tool-argument-protocol strict-retry-once-v1`
in a separate run. Specialist tools advertise `strict: true`, all property names
in `required`, `additionalProperties: false`, and `maxLength: 128` for strings.
Originally optional properties accept `null`; only those declared optional nulls
are omitted before the unchanged host checks and MCP defaults. Defaults are not
sent as schema keywords. For example, `limit: null` retains the delegated limit
of 16 and `offset: null` retains MCP's offset 0. Explicit non-null values keep
their existing validation and meaning. Required fields remain non-nullable.

The same once-only repair and original request/call/time caps apply. In strict
mode, a malformed timestamp receives a fixed `malformed_timestamp` error;
missing timezone remains a separate error. A returned tool page is required for
evidence: generic unavailable/oversize messages do not satisfy successful
execution or a pending correction. Existing protocols retain their behavior.
The launcher tags every preview/result row and verifies the adapter's protocol
acknowledgment. Keep this regime separate from the ongoing historical cohort.

The projection supports the installed flat integer/string schemas. Sample,
role, cutoff and cross-field window constraints remain host-enforced; a schema
cannot replace these checks. Offline tests verify the actual transport wire,
including nullable parameters and `maxLength`; provider acceptance is not yet
live-verified. A provider rejecting a keyword fails the request explicitly,
rather than silently weakening the schema or switching protocols.

### Local operational traces

The trusted launcher may supply `local_trace: {path, item, sample_id}` in a
one-case job. Simple writes bounded JSONL under the ignored
`processing/runtime/simple-agent-local-traces/run-…/00001.jsonl`, using
owner-only directories and mode 0600 files, with exclusive creation. Existing
trace files are preserved. Tracing does not change prompts, requests, budgets,
acceptance or timeout scoring.

Events identify role/tool, declared argument schema keys and observed types,
expected limits, first failure, actual retry, dispatch, returned page status,
parent decision and usage. They exclude argument values, unknown key strings,
model prose, tool rows, credentials and exception text. The distinctions are:
`actual_mcp_timeout` (dispatched call), `suppressed_after_timeout` (later call
not dispatched), `accepted_degraded` (a final judgment accepted after missing
page evidence), and `full_case_timeout` (the entire case expired). Generic
unavailable and oversize replies are recorded separately. The launcher's case
index supplies final status when a supervisor kill prevents adapter shutdown.
A trace is limited to 512 events / 256 KiB; a `trace_limit` event marks truncation.
