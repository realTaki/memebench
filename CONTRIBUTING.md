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

## 2. Run a native Harbor comparison
Use the exact configured model/Harness [native entry](tasks/_harbor/README.md), not the archived standalone launch. Mount both authorized pinned releases on the trusted evaluator, run `--dry-run` first, and use the agreed seed, cohort size, task instruction and resource envelope. Credentials are native runtime inputs, never baked into builds or exposed through provider proxy. Keep raw evidence private. The native runner writes the reconciled aggregate and independent verifier receipts; include the exact revision and source lineage. For hosted Kaggle, see the [native admission status](benchmarks/copy_trading_zeroshot/kaggle/README.md). A historical or fixed-feature hosted result is a separate cohort and requires its pinned execution recipe.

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
