# Copy Trading benchmarks

## Official ranking

The [leaderboard](https://realtaki.github.io/memebench/#current-ranking) compares
matched 200-case runs. New submissions use the [launch-identity release](../tasks/copy_trading/README.md#release-check).
The previous V8 Luna comparison, [archived pilot](#batch01-archive) and
500-case extension are separate cohorts or evidence protocols.

## Run a configuration

Each configuration has one directory with a `config.json` and a `run.sh` entry point. The [Copy Trading task](../tasks/copy_trading/) defines the queue; `tasks/copy_trading/runtime/launch.py` is the shared launcher for this task.

```sh
arm=benchmarks/copy_trading/simple-agent+GPT-6-Luna-Medium
"$arm/run.sh" --dataset . --seed 42 --count 200 --paper-only --case-timeout 300 --preview
"$arm/run.sh" --dataset . --seed 42 --count 200 --paper-only --case-timeout 300 --adapter /path/to/my-agent
```

Run these commands from the repository root using a Python environment with the [task dependencies](../tasks/copy_trading/) installed. Set `PYTHON` to select that interpreter. For third-party agents, use Node.js 22.19+ and run `npm ci`.

The same dataset version, seed, count and filters produce the same queue. `--offset 4` resumes at the fifth case. To split a 200-case run between two workers, give both the same seed and count, use `--offset 0 --stop-offset 100` and `--offset 100 --stop-offset 200`, and write to separate output files. Preview mode lists the selected cases. For a live run, redirect per-case output to `decisions.jsonl` in the arm directory; Git ignores this file. Each row distinguishes an answer, a timeout or an execution error. A timeout sets `follow=false` and contributes zero investment and zero P&L in the replay. Keep execution errors separate.

**Local evidence.** With a bundled adapter, pass `--local-trace` to create a private run directory and per-case index under the Git-ignored `processing/runtime`. The index records starts, answers, timeouts and errors, so a case can still be located if the adapter exits early. Keep detailed events local and publish aggregate results. Preview mode creates no logs.

**Adapters.** Point `--adapter` at a configured local program that handles one case at a time. The launcher runs it from the repository root and writes `{"harness":"…","model":"…","effort":"medium","mcp_config":"…"}` to its standard input. The program writes `{"follow":true}` or `{"follow":false}` to standard output. The MCP configuration supplies separate coin, wallet and timing endpoints for the current case; the controller gives each role only its own observations and tools. [Pi](copy_trading/pi-agent-session%2BGPT-6-Luna-Medium/) and [Codex](copy_trading/codex-sdk%2BGPT-6-Luna-Medium/agent/) include adapters and setup instructions. [Simple Luna/Sol](copy_trading/simple-agent+GPT-6-Luna-Medium/agent/) includes a Pi Codex OAuth transport adapter. All three can be started with the selected arm's `run.sh`. Configure your own model access for live inference. These instructions apply to new runs; the historical batches used separately deployed controllers.

### Infrastructure recovery

Keep genuine 300-second decision timeouts as scored no-follow outcomes. If
the runner or a tool fails outside the agent's control, fix the fault before
retrying the same issued case under the same model, prompt, tools and deadline.
Use the first successful repeat in the official 200-case result, preserving
the original attempt privately and recording each replacement in provenance.
Refresh the published result and ranking together. Keep a changed protocol
in its own cohort.

### Per-case scalar results

The optional scorer outputs `results.jsonl` (one row per scored example)
and `report.md` (aggregate analysis) alongside the compatible aggregate
`results.json`. Use `--case-results-output` and `--report-output` with
`python -m tasks.copy_trading.score_run`. Each row may include a decision,
status, realized and if-follow replay values, adapter wall time, MCP tool
counts, and input/output/cache token and reference-cost statistics. The
runtime records adapter time before scoring. The trusted MCP server counts
calls reaching it, not native tools, lists, or harness-side rejected calls.
No steps, turns, text, sample IDs, or tool names are exported. A historical
receipt may have null measurements; do not paste in another run's timings.
`report.md` records coverage, averages, median, P90 and any price assumptions.

### Step-5 comparison arms

The Simple, Pi and Codex Step-5 arms use `step-5`, reasoning effort `medium`,
and an explicit HTTPS Responses base URL. Export `STEP5_API_KEY`,
`STEP5_BASE_URL` and `STEP5_MODEL=step-5` from the operator's private configuration.
Simple uses an API-key transport, Pi uses its native Responses provider, and
The Codex harness runs through the Codex SDK and uses an isolated custom Responses model provider. No fallback to
OpenAI credentials occurs in these arms.

```sh
arm=benchmarks/copy_trading/simple-agent+Step-5-Medium
"$arm/run.sh" --dataset /path/to/dataset --seed 42 --paper-only \
  --count 1 --case-timeout 780 --preview
```

The same command without `--preview` is a one-case live smoke. The output keeps
usage local, distinct from benchmark accuracy. Codex counts metered SDK
turns; those are not individual HTTP requests. The Simple and Pi counters
report adapter calls and separately identify calls with provider token counts.
Explicitly report any horizon, tool, harness-version or prompt differences
before treating historical numbers as a model-only comparison.

### Step-5 Simple specialist handoff versions

The existing `legacy_json_v1` handoff remains the default for every current arm.
To start a **separately versioned** Simple Step-5 run with natural-language
specialist reports, explicitly select:

```sh
benchmarks/copy_trading/simple-agent+Step-5-Medium/run.sh \
  --specialist-protocol natural_analysis_v1 \
  --dataset /path/to/dataset --seed 42 --count 200 --paper-only --preview
```

Preview uses no model requests. Removing `--preview` uses the configured paid
Step-5 API; obtain the run's budget approval first. Record the handoff version
with the run and compare it separately from historical results.

In `natural_analysis_v1`, specialists finish with ordinary analysis text. The
host attaches 1–3 evidence entries from each specialist's actual, role-bound
tool ledger. Issued evidence references in prose are optional; when absent, the
host selects measured facts before page counts, in ledger order. Unattached
reference IDs are replaced with a marker. The parent treats the prose as
untrusted interpretation, and the structured entries establish provenance.
Raw tool pages, hidden reasoning and model-authored evidence records are not
forwarded as trusted evidence. The final parent response is still strictly
validated as `{"prediction": true}` or `{"prediction": false}`, exported by the
adapter as the existing `follow` Boolean. There are no invented role votes.

This opt-in preserves the existing Boolean target and scoring contract. It
changes the specialist/parent handoff instructions, so it is a new experimental
protocol, not an in-place replacement for earlier results. The tool registry,
cutoffs, 1–3 evidence bound, per-role request/tool-call limits, final output byte
limit and provider output-token cap are unchanged. The selected version is
written to local stderr; detailed logs stay ignored by Git.

For a local chart failure investigation, add `--chart-diagnostics` to the run command and capture stderr privately. Only Coin MCP receives the flag. The chart schema, result, and scoring stay unchanged; supported adapters can log an allowlisted failure category. Queue preview remains identical.

## Contribution run entry points

Use the selected arm's run script and verify `--preview` privately before
running. Reviewers should retain the exact arm, model, effort, auth mode,
seed, dataset version and source commit. A Codex arm that delegates to
three isolated specialists is a different *harness configuration* from a
single interactive Codex session, even if both run the same Codex CLI model.

- [AGY + Gemini 4 Neon](copy_trading/agy+Gemini-4-Neon-Medium/README.md):
  choose explicit Gemini Developer API (`GEMINI_API_KEY`) or a dedicated
  official Google subscription login. Default is queue preview only.
- [Step-5 in Simple, Pi or Codex](copy_trading/simple-agent+Step-5-Medium/README.md):
  use `STEP5_API_KEY`, `STEP5_BASE_URL` and the pinned `STEP5_MODEL`.
- [Simple](copy_trading/simple-agent+GPT-6-Luna-Medium/agent/README.md) and
  [Pi](copy_trading/pi-agent-session+GPT-6-Luna-Medium/README.md) default to
  Codex subscription OAuth. For paid OpenAI API access, provide
  `OPENAI_API_KEY` and explicitly select `MEMEBENCH_SIMPLE_AUTH=api-key`
  (Simple) or `MEMEBENCH_PI_AUTH_MODE=api-key` (Pi).
- [Codex](copy_trading/codex-sdk+GPT-6-Luna-Medium/agent/README.md):
  defaults to the verified official ChatGPT login in the selected Codex
  Home. To use paid OpenAI API instead, explicitly set
  `MEMEBENCH_CODEX_AUTH=api-key` and provide `CODEX_API_KEY`.

A subscription contributes identity and quota, not personal plugins,
project rules, external MCPs, or web data. Native local tools are scoped to
per-case scratch; the evaluator, raw data and credentials are not contestant
tools. Verify isolation on the actual execution environment before claiming
a blind comparison. Keep the private ledger out of public notebook outputs;
submit the aggregate and pinned evidence described in [CONTRIBUTING.md](../CONTRIBUTING.md).

## Batch01 archive

These four reports used an earlier MCP toolset. The frozen
[protocol notes](https://github.com/realTaki/memebench/blob/347f93044ab69fb06123f1b8f361a8901429fd77/benchmarks/README.md)
describe the original roster and scoring. A new seeded run uses a different cohort.

- [Codex · Luna](https://github.com/realTaki/memebench/blob/347f93044ab69fb06123f1b8f361a8901429fd77/benchmarks/copy_trading/codex-sdk%2BGPT-6-Luna-Medium/result.json)
- [Pi · Luna](https://github.com/realTaki/memebench/blob/347f93044ab69fb06123f1b8f361a8901429fd77/benchmarks/copy_trading/pi-agent-session%2BGPT-6-Luna-Medium/result.json)
- [Simple · Luna](https://github.com/realTaki/memebench/blob/347f93044ab69fb06123f1b8f361a8901429fd77/benchmarks/copy_trading/simple-agent%2BGPT-6-Luna-Medium/result.json)
- [Simple · Sol](https://github.com/realTaki/memebench/blob/347f93044ab69fb06123f1b8f361a8901429fd77/benchmarks/copy_trading/simple-agent%2BGPT-6.2-Sol-Medium/result.json)
