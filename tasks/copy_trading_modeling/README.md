# Copy Trading Modeling

The effective [task instruction](harbor/instruction.md) is the single versioned paper-aligned-copy-pnl-v4-modeling-dynamic-t source; maximize simulated realized copy-trade USD P&L. Earlier static-cutoff v3, prediction-oriented and relay runs remain separate historical conditions.

[Native Harbor task](harbor/task.toml) · [Benchmark configurations](../../benchmarks/copy_trading_modeling/) · [Harbor runtime](../_harbor/README.md)

Modeling tests whether an Agent can use historical data to build a decision rule, then apply it to unseen chronological trading signals. Unlike [ZeroShot](../copy_trading_zeroshot/README.md), which gives each question a fresh Agent and 300 seconds, Modeling uses **one persistent Agent, 30 minutes of optional modeling, then one shared 30 seconds × N live budget** (100 minutes for N=200).

## Seeded temporal split

`--seed 42 --size 200` is the default. The trusted evaluator uses the minimum and maximum UTC event timestamps of all eligible signals (same min-16 wallet-history eligibility as ZeroShot). It draws a timestamp uniformly from the middle half of that elapsed time span using the seed, not the middle half of the row counts. The same seeded random generator then samples N distinct signals with event time strictly greater than that cutoff. `--paper-sample` (default) selects the released `is_paper_sample=true` subset after the cutoff; `--no-paper-sample` selects from all eligible post-cutoff signals. The sample scope never changes the seeded time cutoff. Cases are sorted by event timestamp, block, and stable sample ID. A requested size exceeding the post-cutoff pool is rejected; the evaluator does not silently alter the cutoff or substitute data.

## History and sequential execution

| Stage | Available data and actions | Deadline |
| --- | --- | --- |
| Modeling | All queryable pre-cutoff history, local Python/shell/files/model fitting | Up to 1,800 s |
| Live decisions | Same local fitted state, history progressively opened before each issued signal's time/block, and only that current signal | One shared 30 × N s |

`history_catalog` lists the permitted tables: trading, transfers, launches, replies and dated token metadata. `history_query` returns exactly the requested history page as a read-only Parquet artifact under `/query` and a continuation cursor; there is no artificially sampled history, total row quota, or per-page request quota. Use native local tools to analyze the files, choose any modeling method, and retain fitted state in `/work`. Fit history stops at the seeded cutoff. During live evaluation the actual current_signal issuance advances the history boundary, never the preceding submission or an unissued signal. Only observations strictly before the current as-of timestamp (and strictly before its block for block-indexed records) are exposed: dated event records, graduations masked until their actual event time, and launch-bound identity or dated metadata. Eventual outcome labels, history after the current available boundary, later metadata snapshots and scorer-selected example membership are excluded. History between the fit cutoff and issued signal becomes available only during the live phase. This is event-time replay, not a claim that historical observation or ingestion times were independently established.

`seal_fit` begins live answering early. At the fit deadline the existing native Harness interrupts its ongoing fit turn and steers the same session to answer live, using the evaluator’s unchanged shared deadline. Earlier fitted files and history remain; the Agent may continue optimizing during live time. A deliberately interrupted fit turn is recorded separately from a provider/runtime failure. Call `current_signal`, then `submit_follow` with its ordinal and one Boolean. A successful durable submission permits the next signal to be requested, but does not open its history. The actual next current_signal issuance advances visibility; asking for a later ordinal, submitting out of order or after timeout does not advance it. The Agent, native harness context, and local fitted files are not reset per question. The evaluator controls the shared deadline, and only a complete timely ledger can be scored. Return and realized P&L are simulated replay economics, not real trades. The dynamic-t v4 Modeling instruction (2026-12-25 UTC) uses the same [per-signal replay economics](../copy_trading_zeroshot/score_run.py#L170) as ZeroShot: independent $1 entry stakes, proportional additional purchases, original recorded prices and amounts, no added fees, slippage or execution delay, and no total capital cap. Costs of running the Agent are separate. Unlike ZeroShot, the Modeling [native session acceptance and scoring](native_session.py#L98-L121) require all chronological Boolean submissions to be accepted before the shared live deadline. Missing or late answers are not converted into skips; incomplete runs have no valid complete score.

## Run

Download the [shared dataset](../../datasets/download_datasets.py) and [task examples](../download_tasks.py) independently. The Modeling evaluator derives its private roster from those releases; no separate published Modeling dataset or manually specified cutoff is required. With Harbor 0.15.0:

```sh
benchmarks/copy_trading_modeling/simple-agent+GPT-6-Luna-Medium/run.sh \
  --shared /path/to/shared --examples /path/to/examples --seed 42 --size 200
```

Use `--dry-run` to verify the exact source, cutoff, ordered roster, and one native task descriptor without inference. Select the corresponding Pi or Codex SDK configuration to change harness. Local Harbor enforces the same evaluator (2 vCPU/8 GiB) and participant (1 vCPU/6 GiB) limits for all arms. The full dataset and existing OAuth credential are mounted only in the trusted evaluator; the Agent sees read-only requested files and the task MCP, not evaluator files or arbitrary external networking. Model-specific prompts and adapters are under `agent/`. The actual provider-returned model, usage, native phase and verifier receipts are retained privately for reproducibility.

Hosted Kaggle execution remains unqualified. The previous fixed-cutoff, 30-minute fit plus five-minute live design and its local hosted-compatibility test evidence are historical, not results for this seeded protocol ([old specification](https://github.com/realTaki/memebench/blob/48385f4b65238cceb8534cf0c443eb1d9a69dcf7/tasks/copy_trading_modeling/README.md)). Do not mix them with the current Modeling results or the ZeroShot ranking.
