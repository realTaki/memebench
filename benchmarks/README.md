# Copy Trading benchmarks

This is the release surface for the official benchmark ranking and each
configuration's reproducible runner. The historical scores below are pilots,
listed separately from the final ranking. See [Experiments](../experiments/)
for paper comparisons and ablations.

Each configuration has one directory with a `config.json` and a `run.sh` entry point. A directory has a `result.json` only when it includes actual historical results. The [Copy Trading task](../tasks/copy_trading/) defines the queue; `copy_trading/launch.py` is the shared launcher for this task.

```sh
arm=benchmarks/copy_trading/simple-agent+GPT-6-Luna-Medium
"$arm/run.sh" --dataset . --seed 42 --count 10 --paper-only --preview
"$arm/run.sh" --dataset . --seed 42 --count 10 --paper-only --adapter /path/to/my-agent
```

Run these commands from the repository root using a Python environment with the [task dependencies](../tasks/copy_trading/) installed. Set `PYTHON` to select that interpreter. For third-party agents, use Node.js 22.19+ and run `npm ci --prefix benchmarks/copy_trading`.

The same dataset version, seed, count and filters produce the same queue. `--offset 4` resumes at the fifth case. To split a 200-case run between two workers, give both the same seed and count, use `--offset 0 --stop-offset 100` and `--offset 100 --stop-offset 200`, and write to separate output files. Preview mode lists the selected cases. For a live run, redirect per-case output to `decisions.jsonl` in the arm directory; Git ignores this file. Each row distinguishes an answer, a timeout or an execution error. A timeout sets `follow=false` and contributes zero investment and zero P&L in the replay. Keep execution errors separate.

**Local evidence.** With a bundled adapter, pass `--local-trace` to create a private run directory and per-case index under the Git-ignored `processing/runtime`. The index records starts, answers, timeouts and errors, so a case can still be located if the adapter exits early. Keep detailed events local and publish aggregate results. Preview mode creates no logs.

**Adapters.** Point `--adapter` at a configured local program that handles one case at a time. The launcher runs it from the repository root and writes `{"harness":"…","model":"…","effort":"medium","mcp_config":"…"}` to its standard input. The program writes `{"follow":true}` or `{"follow":false}` to standard output. The MCP configuration supplies separate coin, wallet and timing endpoints for the current case; the controller gives each role only its own observations and tools. [Pi](copy_trading/pi-agent-session%2BGPT-6-Luna-Medium/) and [Codex SDK](copy_trading/codex-sdk%2BGPT-6-Luna-Medium/agent/) include adapters and setup instructions. [Simple Luna/Sol](copy_trading/simple-agent+GPT-6-Luna-Medium/agent/) includes a Pi Codex OAuth transport adapter. All three can be started with the selected arm's `run.sh`. Configure your own model access for live inference. These instructions apply to new runs; the historical batches used separately deployed controllers.

**Historical results.** Batch01 contains 500 wallet–token positions. The `copy_replay` metrics cover 498 positions; for the other two, the order of buys and sells within a block was ambiguous. The replay invests $1 on the first buy, then adds or reduces the position in proportion to the source wallet's trades. `gross_buy_usd` is cumulative buy spend, `realized_pnl_usd` is realized profit or loss, and `return_pct` is realized P&L divided by cumulative buy spend, multiplied by 100. The simulation assumes the same execution price, zero delay and zero fees. `matched_classification` covers the 489 cases shared across arms. Keep run diagnostics and token usage local. Report new seeded cohorts separately from the historical batch.


### Step-5 comparison arms

The Simple, Pi and Codex SDK Step-5 arms use `step-5`, reasoning effort `medium`,
and an explicit HTTPS Responses base URL. Export `STEP5_API_KEY`,
`STEP5_BASE_URL` and `STEP5_MODEL=step-5` from the operator's private configuration.
Simple uses an API-key transport, Pi uses its native Responses provider, and
Codex SDK uses an isolated custom Responses model provider. No fallback to
OpenAI credentials occurs in these arms.

For a paired comparison with the published Batch01, use its operator-owned
roster with the matching canonical dataset. The seeded queue on newer dataset
releases is a different cohort. The roster loader checks the sample ID at each
recorded Parquet position before supplying model-safe fields to the adapter.

```sh
arm=benchmarks/copy_trading/simple-agent+Step-5-Medium
"$arm/run.sh" --dataset /path/to/dataset --seed 42 --paper-only \
  --sealed-batch01 /path/to/batch01-manifest.json --count 1 --case-timeout 780 --preview
```

The same command without `--preview` is a one-case live smoke. The output keeps
usage local, distinct from benchmark accuracy. Codex SDK counts metered SDK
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
seed, dataset version and source commit. A Codex SDK arm that delegates to
three isolated specialists is a different *harness configuration* from a
single interactive Codex session, even if both run the same Codex CLI model.

- [AGY + Gemini 4 Neon](copy_trading/agy+Gemini-4-Neon-Medium/README.md):
  choose explicit Gemini Developer API (`GEMINI_API_KEY`) or a dedicated
  official Google subscription login. Default is queue preview only.
- [Step-5 in Simple, Pi or Codex SDK](copy_trading/simple-agent+Step-5-Medium/README.md):
  use `STEP5_API_KEY`, `STEP5_BASE_URL` and the pinned `STEP5_MODEL`.
- [Simple](copy_trading/simple-agent+GPT-6-Luna-Medium/agent/README.md) and
  [Pi](copy_trading/pi-agent-session+GPT-6-Luna-Medium/README.md) default to
  Codex subscription OAuth. For paid OpenAI API access, provide
  `OPENAI_API_KEY` and explicitly select `MEMEBENCH_SIMPLE_AUTH=api-key`
  (Simple) or `MEMEBENCH_PI_AUTH_MODE=api-key` (Pi).
- [Codex SDK](copy_trading/codex-sdk+GPT-6-Luna-Medium/agent/README.md):
  defaults to the verified official ChatGPT login in the selected Codex
  Home. To use paid OpenAI API instead, explicitly set
  `MEMEBENCH_CODEX_AUTH=api-key` and provide `CODEX_API_KEY`.

A subscription contributes identity and quota, not personal plugins,
project rules, external MCPs, or web data. Native local tools are scoped to
per-case scratch; the evaluator, raw data and credentials are not contestant
tools. Verify isolation on the actual execution environment before claiming
a blind comparison. Keep the private ledger out of public notebook outputs;
submit the aggregate and pinned evidence described in [CONTRIBUTING.md](../CONTRIBUTING.md).
