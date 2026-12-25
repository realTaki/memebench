# Copy trading benchmark: 500-case extension

- Configuration: `simple-agent` · `gpt-6-luna` · `medium` · `subscription_oauth`.
- Evaluator: `077cc43273d842373c1b977b5d48dfd864adcfef`; configuration: `benchmarks/copy_trading/simple-agent+GPT-6-Luna-Medium/config.json`.
- Cohort: `takiwang/meme-bench` V9; seed 42; paper only: true; 500 scored (500 answers, 0 timeouts).
- Replay: 51/500 followed (10.20%); USD 110.43 invested; USD 0.44 P&L; ROI 0.40%.

## Decision time and tool use

| Metric | Measured cases | Mean | Median | P90 |
| --- | ---: | ---: | ---: | ---: |
| Decision time in seconds (answered only) | 500/500 | 47.49 | 45.95 | 54.97 |
| Time to timeout in seconds | 0/500 | — | — | — |
| MCP calls received | 500/500 | 18.51 | 18.00 | 20.00 |
| Distinct registered MCP tools | 500/500 | 17.99 | 18.00 | 18.00 |

P90 uses nearest rank. Unknown values are excluded, not counted as zero. Timeouts count as no-follow for replay, not as model decisions. Decision time includes model and tool waits, but excludes queue and scoring. MCP counts include rejected call requests that reach the trusted handler; listings, delegations and native tools are excluded.

## Tokens and API-equivalent cost

- Token coverage: 500/500 selected attempts. Known partial metering remains in the per-case record and is excluded from quote totals.
- Input: 24,404,718; cached: 329,088; uncached: 24,075,630; output: 309,536; cache hit: 1.35%.
- Cost coverage: 500/500 selected attempts.
- API-equivalent base: USD 2.5656; reference range: USD 2.5656 to 2.5656.
- Base cost per task (500 measured): USD 0.005131 mean, 0.004352 median, 0.007378 P90.
- [Provider list rates](https://developers.openai.com/api/docs/models/gpt-6-luna), checked 2026-12-12; standard tier.

The base uses short-context rates without cache-write premiums. The range allows for those premiums and unknown long requests. These are list-price estimates for selected attempts, not actual bills or the cost of discarded attempts and restarts. Reasoning, when reported, is already included in output tokens.

## Scope and provenance

This optional 500-case extension is separate from the same-task 200-case website leaderboard. The first 200 public rows are exactly identical to the [published baseline](../v9-paper-seed42-200/results.jsonl). See [execution provenance](provenance.json) for cohort boundaries, pinned source revisions and matched replacements.
