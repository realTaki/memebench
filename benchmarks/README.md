# Copy Trading benchmarks

**Tasks:** ZeroShot’s model/harness runs and published ranking are below; [Modeling entries and results](copy_trading_modeling/README.md) are separate. Both have [local Harbor entry points](../tasks/_harbor/README.md).

## Official ranking

The [leaderboard](https://realtaki.github.io/memebench/#current-ranking) compares
matched 200-case runs. New submissions use the [launch-identity release](../tasks/copy_trading_zeroshot/README.md#release-check).
The previous V8 Luna comparison, [archived pilot](#batch01-archive) and
500-case extension are separate cohorts or evidence protocols.

## Reproduce a published run

The `code_commit` in each scorecard is the original execution revision.
A Git author correction changed commit IDs but not the source trees. To
check out those exact revisions, run the block below from a current full
clone. It creates an independent directory without modifying your checkout
or calling a model.

<details>
<summary>Restore the public snapshots and verify their original hashes</summary>

Each line maps **original commit → current commit → original parent**.
The command copies only the public trees and restores the parent line in
each commit. It checks the resulting ID before checkout. The snapshots are
shallow, not a replacement for the repository history.

```sh
(
  set -eu
  dst=$(mktemp -d)
  git init -q "$dst"
  while read -r old current parent; do
    restored=$(git cat-file commit "$current" |
      sed "2s/^parent .*/parent $parent/" |
      git -C "$dst" hash-object -w -t commit --stdin)
    test "$restored" = "$old"
    echo "$old" >> "$dst/.git/shallow"
    git rev-parse "$current^{tree}" >> "$dst/.git/trees"
  done <<'PINS'
0697d531501f03e389ae3480fc5007df0a654d81 1e4afcc62c18f4ea00a23cedb4adfb007674eeac ae3d34d605abb7670892b7e07f5390051ebbf9ed
077cc43273d842373c1b977b5d48dfd864adcfef f92bce71547b25f11dff367e5d559f39eb6587b9 df0f5946c5d4ac0b740cd1f11cfb3b3f7b21b953
186d27e3bc275e5b6004fda5de92e638f674ed56 d0d4e471a1f9886ee69e7c6fc8d78ea085422d8a 035494a30cf1efe6b4dc20ae8b2f7f421efe86a8
254d84b086ede29d741b97cef599230d58b0b24d a47860b5bed0c6cc426abfba701fae2ff496ffd9 8cf08a32ed03456dd8d8264697e7876e20f6141a
347f93044ab69fb06123f1b8f361a8901429fd77 f8692bf8e3f25df537a8acaa9f2f875f57a341bc f23da6059e37745db70b4cd8e422c498b9510b0c
3a3331cdd6f8e1656dec9e2d705516946a365242 a8c2493233be0ed94e2d945d190497fa89548243 d56e7dc421192bf3d2e58dba460514f884c7054c
40255ee4a314c965bde5016be90c3dfdb810b785 32e2f528cf5e1870feeb9dd33bb709972222d53c 4f776b72a654e05b591265f89df5df573be59e1e
4b666287f3ee53ca7dab74587279a34d1996ffbc 4224d2d439addc343c741811dc66b66ec4946a32 cf0d971f1b70df81377b2df4cf27da2d2f7479e2
7ec2f5702fad150a201544bde857cb0e407f06b4 7e7a7d83fce6d669525d674cbcbd8442e4d3ab3e bcaecacafc2453e4f2c32a58915d4f555584a20b
8249788b0eabc3c728b830a2d257bf9182a7f62e 5e5cb8e48916197f611c4629fa932b0710de0a95 644bb8a12c24707831592708e77d505417fe8570
8ad4657328f011cd0a9910666dae47babd1a6c9e 51da22110843c40bdd657cf18c47b725898cee19 f0235c26a9ad95cc156595dd45bea64984cf609d
918a4e560ca61cfc9e05fdcf798a7d0af1e6913e f5d6dea152d2c999456b18e6b2543229b0008549 0e15f87123e20b0bee84a9378538f5f2e7c94ec2
c512e66f9df64874afd84dea1fd128a69c8680dd 2d1c788a9db628257b6aeef242f0ae7fd57cb60d 40255ee4a314c965bde5016be90c3dfdb810b785
cb34f593719fd6e2aa91265a8f89a97aed941055 fa6e484158f125f67f732c7c89eba3aab4d594d1 7f96b7c3bc1a2c3e0ce5299fc9301773e5d0b620
d73c187c5fdc1df6af82c47dc811229f5da5c779 0738719d1505c8d3e9ce2d5a2d74b402fa43a4d3 f6eabbafbfa7bd5e9c0998c53715b68aa38d1072
f0235c26a9ad95cc156595dd45bea64984cf609d aadd47fcd342e34aa321877e2a5beee9ff14bcdb 7ec2f5702fad150a201544bde857cb0e407f06b4
PINS
  git pack-objects --stdout --revs < "$dst/.git/trees" |
    git -C "$dst" index-pack --stdin >/dev/null
  git -C "$dst" checkout -q --detach 40255ee4a314c965bde5016be90c3dfdb810b785
  echo "Step-5 Simple snapshot: $dst"
)
```

In the printed directory, run `git checkout --detach <code_commit>` for
another scorecard. This recipe covers the public revisions referenced
by the published results. The Sol recovery runs also used temporary
instrumentation revisions that were never on public main. See the
[Codex source recovery recipe](copy_trading_zeroshot/codex-sdk+GPT-6.2-Sol-Medium/v9-paper-seed42-200/report.md#reconstruct-the-exact-recovery-source)
and each run’s `provenance.json`.

</details>


## Run a configuration

Each configuration has one directory with a `config.json` and a `run.sh` entry point. The [Copy Trading task](../tasks/copy_trading_zeroshot/) defines the queue; `tasks/copy_trading_zeroshot/runtime/launch.py` is the shared launcher for this task.

```sh
arm=benchmarks/copy_trading_zeroshot/simple-agent+GPT-6-Luna-Medium
"$arm/run.sh" --dataset . --seed 42 --count 200 --paper-only --case-timeout 300 --preview
"$arm/run.sh" --dataset . --seed 42 --count 200 --paper-only --case-timeout 300 --adapter /path/to/my-agent
```

Run these commands from the repository root using a Python environment with the [task dependencies](../tasks/copy_trading_zeroshot/) installed. Set `PYTHON` to select that interpreter. For third-party agents, use Node.js 22.19+ and run `npm ci`.

The same dataset version, seed, count and filters produce the same queue. `--offset 4` resumes at the fifth case. To split a 200-case run between two workers, give both the same seed and count, use `--offset 0 --stop-offset 100` and `--offset 100 --stop-offset 200`, and write to separate output files. Preview mode lists the selected cases. For a live run, redirect per-case output to `decisions.jsonl` in the arm directory; Git ignores this file. Each row distinguishes an answer, a timeout or an execution error. A timeout sets `follow=false` and contributes zero investment and zero P&L in the replay. Keep execution errors separate.

**Local evidence.** With a bundled adapter, pass `--local-trace` to create a private run directory and per-case index under the Git-ignored `processing/runtime`. The index records starts, answers, timeouts and errors, so a case can still be located if the adapter exits early. Keep detailed events local and publish aggregate results. Preview mode creates no logs.

**Adapters.** Point `--adapter` at a configured local program that handles one case at a time. The launcher runs it from the repository root and writes `{"harness":"…","model":"…","effort":"medium","mcp_config":"…"}` to its standard input. The program writes `{"follow":true}` or `{"follow":false}` to standard output. The MCP configuration supplies separate coin, wallet and timing endpoints for the current case; each session is bound to that case and has the same 18 data tools. [Pi](copy_trading_zeroshot/pi-agent-session%2BGPT-6-Luna-Medium/) and [Codex](copy_trading_zeroshot/codex-sdk%2BGPT-6-Luna-Medium/agent/) include adapters and setup instructions. [Simple Luna/Sol](copy_trading_zeroshot/simple-agent+GPT-6-Luna-Medium/agent/) includes a Pi Codex OAuth transport adapter. All three can be started with the selected arm's `run.sh`. Configure your own model access for live inference. These instructions apply to new runs; the historical batches used separately deployed controllers.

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
`python -m tasks.copy_trading_zeroshot.score_run`. Each row may include a decision,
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
the Codex harness runs through the Codex SDK and uses an isolated custom Responses model provider. No fallback to
OpenAI credentials occurs in these arms.

```sh
arm=benchmarks/copy_trading_zeroshot/simple-agent+Step-5-Medium
"$arm/run.sh" --dataset /path/to/dataset --seed 42 --paper-only \
  --count 1 --case-timeout 300 --preview
```

The same command without `--preview` is a one-case live smoke. The output keeps
usage local, distinct from benchmark accuracy. Codex counts metered SDK
turns; those are not individual HTTP requests. The Simple and Pi counters
report adapter calls and separately identify calls with provider token counts.
Explicitly report any horizon, tool, harness-version or prompt differences
before treating historical numbers as a model-only comparison.

### Simple Agent consultations

Step-5 and GPT use the same [Simple Agent loop](../tasks/copy_trading_zeroshot/agent/README.md).
In `agent-autonomy-v2` the coordinator can answer directly or consult any
analyst repeatedly. The host passes through the analyst's text as analysis,
not as a verified vote. Tool errors that the model can correct are returned
under their original call IDs. The coordinator's final answer is still
`{"prediction": true}` or `{"prediction": false}`, exported as `follow`.
Keep older handoff protocols and results separate when comparing scores.

For a local chart failure investigation, add `--chart-diagnostics` to the run command and capture stderr privately. Each bound MCP receives the flag. The chart schema, result, and scoring stay unchanged; supported adapters can log an allowlisted failure category. Queue preview remains identical.

## Contribution run entry points

Use the selected arm's run script and verify `--preview` privately before
running. Reviewers should retain the exact arm, model, effort, auth mode,
seed, dataset version and source commit. The bundled Codex arm with optional isolated analysts differs from a
single interactive Codex session, even if both run the same Codex CLI model.
Simple handles calls in response order. Pi and Codex can run independent
analyst sessions concurrently. Pi uses parallel readers for all five models;
`MEMEBENCH_PI_MCP_RELAY=serial` is a separate timing treatment. Neither
scheduling nor protocol changes should be silently applied to earlier scores.

- [AGY + Gemini 4 Neon](copy_trading_zeroshot/agy+Gemini-4-Neon-Medium/README.md):
  choose explicit Gemini Developer API (`GEMINI_API_KEY`) or a dedicated
  official Google subscription login. Default is queue preview only.
- [Step-5 in Simple, Pi or Codex](copy_trading_zeroshot/simple-agent+Step-5-Medium/README.md):
  use `STEP5_API_KEY`, `STEP5_BASE_URL` and the pinned `STEP5_MODEL`.
- [Simple](copy_trading_zeroshot/simple-agent+GPT-6-Luna-Medium/agent/README.md) and
  [Pi](copy_trading_zeroshot/pi-agent-session+GPT-6-Luna-Medium/README.md) default to
  Codex subscription OAuth. For paid OpenAI API access, provide
  `OPENAI_API_KEY` and explicitly select `MEMEBENCH_SIMPLE_AUTH=api-key`
  (Simple) or `MEMEBENCH_PI_AUTH_MODE=api-key` (Pi).
- [Codex](copy_trading_zeroshot/codex-sdk+GPT-6-Luna-Medium/agent/README.md):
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
[protocol notes](https://github.com/realTaki/memebench/blob/f8692bf8e3f25df537a8acaa9f2f875f57a341bc/benchmarks/README.md)
describe the original roster and scoring. A new seeded run uses a different cohort.

- [Codex · Luna](https://github.com/realTaki/memebench/blob/f8692bf8e3f25df537a8acaa9f2f875f57a341bc/benchmarks/copy_trading/codex-sdk%2BGPT-6-Luna-Medium/result.json)
- [Pi · Luna](https://github.com/realTaki/memebench/blob/f8692bf8e3f25df537a8acaa9f2f875f57a341bc/benchmarks/copy_trading/pi-agent-session%2BGPT-6-Luna-Medium/result.json)
- [Simple · Luna](https://github.com/realTaki/memebench/blob/f8692bf8e3f25df537a8acaa9f2f875f57a341bc/benchmarks/copy_trading/simple-agent%2BGPT-6-Luna-Medium/result.json)
- [Simple · Sol](https://github.com/realTaki/memebench/blob/f8692bf8e3f25df537a8acaa9f2f875f57a341bc/benchmarks/copy_trading/simple-agent%2BGPT-6.2-Sol-Medium/result.json)
