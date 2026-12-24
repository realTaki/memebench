# Codex SDK agent

MEMEBench uses the upstream [OpenAI Codex SDK](https://github.com/openai/codex/tree/main/sdk/typescript).
In `agent-autonomy-v2`, the coordinator can decide directly, query the
18 data tools or consult selected subagents via `delegate_specialists` with
coordinator-authored `{role, prompt}` tasks. Each
consultation gets a separate thread and scratch directory. The coordinator
can consult the same subagent again with custom instructions. Each nonempty
subagent reply is forwarded as text, without imposing JSON, interpreting
references or certifying claims. The final Boolean decision is the
coordinator's (with native `outputSchema` on GPT arms). All sessions share
the same case deadline (300 seconds by default).

The historical four-turn protocol required all three analysts. Use the
original execution commit for published scores. Do not merge results
across protocols, including earlier structured analyst handoffs.

## Tool delivery

The pinned CLI can otherwise truncate the middle of an MCP page yet leave
its original continuation offset intact. For the bound data and consultation
tools only, the launcher uses the official
[per-tool output allowance](https://learn.chatgpt.com/docs/config-file/config-reference)
(`mcp_servers.<id>.tools.<tool>.output_token_limit`). It allows one token per
byte of the server's maximum serialized page, with the CLI's own serialization
allowance. This is a transport setting, **not** a model generation limit.
Provider context windows still apply. Request smaller pages as needed;
a rejected oversized page must be retried at the same offset.

In CLI code mode, the JavaScript tool receives the MCP page before the
console formats it. The console can abbreviate long output independently.
For example, given the result of a history call, inspect a small projection
instead of dumping raw JSON:

```js
const { rows, count, next_offset } = JSON.parse(result.content[0].text);
text({ pageRows: rows.length, count, next_offset,
       blocks: rows.slice(0, 3).map(row => row.block_id) });
```

A continuation is relative to the entire returned page, not the lines
printed. Process all needed rows in the tool or re-read the same offset with
a smaller limit if the display was incomplete.

## Run

Use Linux and Node.js 22.19+, and install the shared locked dependencies with `npm ci`. The lockfile pins the official Codex SDK and bundled CLI to 0.174.0. Set `PYTHON` if your task/MCP dependencies are in a separate Python environment. The adapter uses your existing ChatGPT Codex login (or your selected `CODEX_HOME`); use `npm exec --prefix benchmarks/copy_trading_zeroshot -- codex login` if needed. To use a different native CLI, set `MEMEBENCH_CODEX_BIN` and record the version for comparisons.

```sh
arm=benchmarks/copy_trading_zeroshot/codex-sdk+GPT-6-Luna-Medium
"$arm/run.sh" --dataset . --seed 42 --count 10 --paper-only --preview
"$arm/run.sh" --dataset . --seed 42 --count 10 --paper-only
```

Native tools require a fresh scratch directory, no readable dataset, task source, or credential files and an isolated network namespace. Each role must pass the native sandbox preflight before inference; a host without these capabilities stops. MCP bridges are trusted local controllers.

Add `--local-trace` to a run to retain per-role questions, answers, and the
consulted role names (with redaction and trace-only length limits). The launcher prints a private
run directory under ignored `processing/runtime/sdk-local-traces/` to stderr.
The decision stream and public summaries are unchanged. Leave these files
local; they contain benchmark input and output. This option makes no extra
model requests, and previews never create traces.

### Authentication

GPT arms default to your local Codex subscription login (`MEMEBENCH_CODEX_AUTH=oauth`).
Select a personal login with `CODEX_HOME` if you have several. Ambient API keys are
omitted from this route. Use local interactive `codex login` to establish the
login; keep its credential file on your own computer. Before inference, the
adapter confirms the file-store login through the official `codex login status`
command. API-key, signed-out, and unrecognized status stop the OAuth route;
status output is discarded. No automatic login or logout is performed.

For an API-funded run, explicitly set `MEMEBENCH_CODEX_AUTH=api-key` and provide
`CODEX_API_KEY` to just the run process. The adapter uses a fresh private Codex
home and the official OpenAI API provider. Missing keys stop before inference;
this mode never falls back to a subscription. Both GPT arm entry points support
this selector. Preview remains a credential-free queue preview.

```python
# Kaggle: install dependencies first; then inject the secret for this trusted run.
import os, subprocess
from kaggle_secrets import UserSecretsClient
key = UserSecretsClient().get_secret("CODEX_API_KEY")
env = {**os.environ, "MEMEBENCH_CODEX_AUTH": "api-key", "CODEX_API_KEY": key}
subprocess.run(["benchmarks/copy_trading_zeroshot/codex-sdk+GPT-6-Luna-Medium/run.sh",
                "--dataset", "/kaggle/input/datasets/takiwang/memebench",
                "--task-dataset", "/kaggle/input/datasets/takiwang/memebench-copytrading-task", "--seed", "42",
                "--count", "10", "--paper-only"], env=env, check=True)
```

The model ID and reasoning setting remain those of the selected arm. API and
subscription model access can differ: an unavailable model returns an error,
rather than substituting a model or billing route. Native Linux sandbox support
is still required; Kaggle's runtime must pass that same check.

Each adapter decision carries `auth_mode` (`subscription_oauth` or `api_key`)
and `auth: {mode, provider}`, and `--local-trace` records
the same non-secret metadata. Record the auth mode with submitted results so the
routes can be compared separately. Step-5 continues to use its existing
`STEP5_API_KEY` custom-provider route.

The CLI receives the key through its supported `CODEX_API_KEY` environment
variable, not prompt text or command arguments. Sandbox probes omit API keys and require other processes’ environment files
to be unreadable in API mode;
model shells inherit an empty environment, and the task MCP processes receive
only their controlled environment. Personal plugins are disabled in both modes,
while the built-in native tools and exact role-specific MCP configuration remain.
No account credentials are copied or printed.

References: [official non-interactive authentication](https://developers.openai.com/codex/noninteractive/)
and [official configuration reference](https://developers.openai.com/codex/config-reference/).
These paths have offline/mock coverage; a paid API or subscription call is a
separate run and has not been performed by the authentication setup.

### Completed-turn deadline boundary

The launcher owns one monotonic deadline for setup, specialist work, and the
parent decision. A valid final frame is accepted only after its SDK
`turn.completed` event is observed strictly before that deadline and the
original specialist and final-decision contracts pass. A parseable partial
answer is not terminal evidence.

The trusted adapter atomically seals a private, owner-only, attempt-bound
completion receipt. The outer process may preserve that completed decision
when CLI cleanup hangs or exits nonzero afterward; these cleanup faults are
reported separately. Missing, stale, malformed, or late receipts are not
accepted. The outer process still kills the complete process group at its
deadline. `elapsed_seconds` remains total observed wall time, including cleanup;
the receipt's private monotonic timestamp identifies actual terminal receipt.
The scoring schema, prompts, MCP queries, and specialist report contract are
unchanged by this lifecycle fix.

Receipt acceptance additionally requires complete native metering for every
requested turn, including the coordinator: integer token counts, consistent totals and cache
subsets, and matching requested/metered turn counts. Optional cache-write and
reasoning counters are checked when present. Receipt opens are nonblocking and
reject non-regular files before reading, including owner-created FIFOs.


## Harbor native direct route

The disposable Harbor Agent uses the pinned upstream Codex SDK and its
bundled native CLI. The selected existing native subscription login is
materialized at runtime as a private writable `CODEX_HOME/auth.json` inside
the Agent; the original host auth source is read-only. No login token,
personal configuration, or provider proxy is part of the build or MCP
evaluator. Native Codex makes its own subscription requests and may refresh
its runtime credential. The outer disposable container remains the shell
execution boundary for the Harbor arm, while native tools, compaction and
MCP behavior are unchanged. The task/model/Harness choice is explicit.

The adapter records native SDK turn usage in
`/tmp/memebench-provider.jsonl` (`source: codex-sdk-turn`); an SDK turn may
contain multiple provider calls. It reports requested model, actual native
token counts when provided, and observed native turn completion/failure
without inventing returned model revisions or HTTP response status.
