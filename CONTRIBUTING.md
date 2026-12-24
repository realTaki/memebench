# Contribute to MEMEBench

Run one model/harness configuration on your own Kaggle account with your own
provider access, then submit a small report and `results.json`. Reviewers check
the exact saved Notebook version and its output before accepting the result.
This follows [NMMS's execution-evidence workflow](https://github.com/realTaki/native-model-memory-safety/blob/main/EVIDENCE.md),
with MEMEBench's aggregate-only publication policy.

**Data compatibility:** New submissions from this checkout use [shared MEMEBench data V1](https://www.kaggle.com/datasets/takiwang/memebench/versions/1) and [CopyTrading examples V1](https://www.kaggle.com/datasets/takiwang/memebench-copytrading-task/versions/1)
and `launch-identity-raw-v2`. Check both numbered inputs and the matching source commit
before spending any budget. If the exact release is unavailable, use synthetic
smoke only. Reproduce published V9 and V8 results with their original dataset
versions and pinned commits; an unchanged queue does not mean the agent saw
the same issuance text. Keep unpublished
notebooks and detailed execution evidence private until their cells, output
and artifacts are reviewed. The repository's synthetic example is an
unscored setup check, not a benchmark result.

## 1. Agree on the comparison

Open an [evaluation proposal](https://github.com/realTaki/memebench/issues/new?template=evaluation.md)
or join an existing one. Specify the model, harness, question, expected cost and
sample count before running. Use seed 42, paper-only and
200 cases for the main comparison. The 500-case extension is separate.
Other pilots are exploratory. See the [preflight](tasks/copy_trading_zeroshot/README.md#release-check).

Pin these in a publishable run configuration at a full Git commit:

- Task and scoring protocol; exact dataset owner/slugs and numbered versions.
- Queue seed, original count and `paper_only` filter. Use the task's queue, not a
  hand-maintained question list. Same dataset, code and queue settings give the
  comparison its common sample order. Resume with zero-based `offset` while
  retaining the original count; merge disjoint shards before scoring.
- Requested and returned model IDs (record an unavailable server revision as
  unknown), provider, reasoning tier and supported sampling settings.
- Authentication mode (`api_key` or `subscription_oauth`), separately from the
  harness and model.
- Harness and dependency versions/lockfiles; role prompts, tool schemas, argument
  and specialist protocols, budgets, timeout and recovery rules.
- Tool/access policy: historical observations strictly before decision time T
  (and trigger block where applicable); the trigger is visible only through the
  sample. Metadata must have suitable historical provenance. Web search,
  `web_fetch` and other external retrieval are disabled for the answering agent.
  Provider inference access remains available to the trusted transport.

Use [the task instructions](tasks/copy_trading_zeroshot/README.md) and
[the comparison contract](docs/benchmark-comparison.md) for the runner and MCP
boundary. Keep the dataset, labels, scorer and credentials on the trusted side;
the answering agent receives only its issued observation and role-bound tools.
A same-user notebook with unrestricted shell access to the data needs an
isolation fix before it qualifies as a blind run.

Modern and original-paper protocols are separate comparisons. A paper-subset
filter alone establishes neither the authors' original split nor historical
score reproduction. Compare harnesses with the same model/settings; call a
comparison with multiple changed factors a **system comparison**. Keep changes
to prompts, schemas or acceptance rules in separately identified runs.

## 2. Run in your own Kaggle notebook

For Simple Luna and Step-5, start with the [Kaggle Kit](kaggle-kit/). It handles
checkout, private queue preview, API-key execution and scoring. For those arms,
edit only the settings cell and follow the evidence checklist below. Download
the outer notebook from the same full commit used in its `COMMIT` setting.
The Kit links to the current template and both pinned V1 datasets.

1. Check out the full agreed commit and install its pinned dependencies. Attach
   the two exact authorized dataset versions. Show these identities and the safe run
   configuration in the notebook's saved output.
2. For API access, add your provider key through **Kaggle Secrets**, grant it to
   this notebook, and load it into the trusted provider transport. For supported
   subscription access, use the provider's official login flow and the harness's
   documented credential location in a private environment. Record the mode
   independently: Codex or Gemini harness selection alone does not determine
   API versus subscription billing. Keep values, authorization
   headers and credential files out of cells, printed environment dumps and
   output artifacts. You control the provider account, billing and run budget.
3. Use the selected arm's documented `run.sh` entry point. Check its `--preview`
   privately first; preview contains sample identifiers. Execute the planned
   queue, then score the frozen decisions with the pinned trusted evaluator
   through `python -m tasks.copy_trading_zeroshot.score_run` (see its `--help`).
4. Preserve detailed logs, decisions, tool failures and token usage in private
   `log/` or `processing/` storage outside public Kaggle outputs and Git. The
   notebook should save only its safe setup summary and aggregate `results.json`
   in its published output directory. Inspect notebook cells, stdout, stderr,
   attachments and output files before sharing. Dataset access and historical
   notebook versions also need review when changing visibility.
5. Use **Save & Run All**, wait for execution to finish, and record the numbered
   Notebook version. A quick save or a mutable “latest” link is source, not
   evidence of a completed execution.

Score in the trusted checkout after the run, not inside the answering
agent. Prepare a private metadata JSON using the public schema's fields except
`metrics`. The Boolean copy-trading launcher uses prediction
`follow-bool-v1` and score `wallet-coin-replay-gross-buy-v1`:

```sh
python -m tasks.copy_trading_zeroshot.score_run --dataset "$DATASET" \
  --ledger /private/decisions.jsonl --metadata /private/run-metadata.json \
  --output /kaggle/working/results.json
```

Pin `code_commit` to the checkout SHA and `configuration.sha256` to the
tracked file at `configuration.path`. The scorer checks the full ordered
ledger against the pinned queue and requires every item to be answered or
an explicit timeout. Resolve execution errors privately before exporting.
When nobody follows, the ROI is `null`.

A timeout keeps its own local status and counts as no-follow in economic replay.
An execution error stays missing until investigated; it is never silently turned
into a negative prediction. State the exclusion/retry policy in the pinned
configuration and keep its case-level audit trail privately. Accepted aggregate
results need a defined scoring population. Report small or inconclusive results
at their actual scope, including contrary findings.

## 3. Submit the aggregate result

Open a PR titled `[Result] copy_trading_zeroshot / <harness> / <model>` with:

- The proposal issue and a short finding, including its limitations.
- A link to the exact numbered Kaggle Notebook execution, its `owner/slug/version`
  reference, and the full source commit. Keep this execution link in the PR,
  outside `results.json`, so the saved file remains byte-for-byte unchanged
  when the version number becomes known. Reviewers must have authorized access
  to that version and its saved outputs.
- The notebook-generated `results.json`, conforming to the
  [contribution result schema](tasks/copy_trading_zeroshot/results.schema.json), plus its
  SHA-256 in the PR description. Keep the hash outside the JSON it hashes.
- A safe pinned configuration file and instructions for rerunning and rescoring.
  Its source path and SHA-256 go in `results.json`; include all settings listed
  above, including the scorer's implementation/revision and cohort policy.

Place a new result under
`benchmarks/copy_trading_zeroshot/<harness>+<model>-<tier>/<run-name>/results.json`.
Keep prior accepted runs distinct. Add a narrow allowlist entry in
`benchmarks/.gitignore` for the submitted report/configuration/result files;
leave operational outputs ignored. The schema is for **new contribution
receipts**. The [Batch01 archive](benchmarks/README.md#batch01-archive) retains the original format.

Public metrics are scored sample count, followed count, cumulative purchase
USD, realized P&L USD and return percentage. Following starts at $1 and includes
proportional later buys. Use `null` for ROI when cumulative investment is zero.
The contributor receipt, `results.json`, retains its existing schema.

For a reviewed scalar release, use the same scorer with
`--case-results-output results.jsonl --report-output report.md`. The JSONL
has one row per ordinal: decision/status, the realized replay, the
counterfactual if-follow replay, measured adapter wall time, trusted MCP
counts, and token and reference-price numbers where available. Publish
averages, median, P90 and coverage in `report.md`, not per-case rows. A
price estimate uses dated provider list rates and is not an invoice,
especially for subscription or sponsored accounts. A timeout is an economic
skip, not a model vote. Unknown measurements stay null.

Share only code, safe configuration, aggregate results and the reviewed
scalar result files. Keep wallet, token and sample identifiers, tool names,
per-step/turn records, raw prompts or answers, transcripts, credentials,
and detailed traces out of the PR and public Notebook. Do not combine old
predictions with a different attempt's measurements.

## 4. Review and independent replication

Reviewers check the pinned notebook code actually calls the declared harness
and evaluator, uses the declared dataset/configuration, and creates the result
from that execution rather than copying a previously prepared result. For the
Kit, compare every non-settings cell's source and order in the numbered
notebook against the template at the declared commit, ignoring execution
counters and outputs. Check settings against the approved proposal. Trace
metrics back to the saved aggregate output and inspect cutoff/isolation and
failure-accounting behavior. Review contributor code before running it; use
reviewer-controlled credentials only in a trusted environment, never in a PR
workflow with repository secrets.

Fetch the exact version into a **new empty directory** using Kaggle CLI 2.2.5+
([official CLI](https://github.com/Kaggle/kaggle-cli)):

```sh
receipt_dir=$(mktemp -d)
kaggle kernels output OWNER/SLUG/VERSION -p "$receipt_dir" --file-pattern '^results[.]json$'
sha256sum "$receipt_dir/results.json" path/to/submitted/results.json
cmp "$receipt_dir/results.json" path/to/submitted/results.json
```

Also verify the configuration hash against its file at the declared commit;
confirm aggregate arithmetic, denominators and protocol match the report.
Download/version-access failure leaves the result **awaiting evidence**. Matching
hashes establish file equality with the retrieved artifact, not independent
proof that the declared model ran. The code and execution review establishes
what that artifact supports.

Record **reviewed** when the evidence checks pass. Record **independently
replicated** only after another contributor executes the pinned comparison and
reports their own numbered run. Allow sampling/model variability; compare scope,
uncertainty and effect sizes rather than requiring identical model decisions.
Preserve conflicting runs and explain protocol differences. A correction PR
links the affected result and updates the conclusion while Git preserves the
prior report; a discrepancy or failed replication alone is not fabrication.

Use `Closes #123` when a PR completes its issue and `Refs #123` for partial work.
Credit result authors and independent verifiers separately, with their run links.
Keep the public progress summary aligned with reviewed results. See
[citation and data-release guidance](docs/data-release.md) for attribution and
rights; third-party artifacts retain their own terms. Substantive research
contributions can inform manuscript authorship discussions with the project team.
