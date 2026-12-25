# Copy trading benchmark: 500-case extension

- Configuration: `pi-agent-session` · `gpt-6-luna` · `medium` · `subscription_oauth`.
- Evaluator: `077cc43273d842373c1b977b5d48dfd864adcfef`; configuration: `benchmarks/copy_trading/pi-agent-session+GPT-6-Luna-Medium/config.json`.
- Cohort: `takiwang/meme-bench` V9; seed 42; paper only: true; 500 scored (499 answers, 1 timeout).
- Replay: 9/500 followed (1.80%); USD 19.18 invested; USD -0.0043 P&L; ROI -0.02%.

## Decision time and tool use

| Metric | Measured cases | Mean | Median | P90 |
| --- | ---: | ---: | ---: | ---: |
| Decision time in seconds (answered only) | 499/500 | 17.53 | 16.40 | 23.01 |
| Time to timeout in seconds | 1/500 | 300.11 | 300.11 | 300.11 |
| MCP calls received | 500/500 | 18.11 | 18.00 | 19.00 |
| Distinct registered MCP tools | 500/500 | 17.95 | 18.00 | 18.00 |

P90 uses nearest rank. Unknown values are excluded, not counted as zero. Timeouts count as no-follow for replay, not as model decisions. Decision time includes model and tool waits, but excludes queue and scoring. MCP counts include rejected call requests that reach the trusted handler; listings, delegations and native tools are excluded.

## Tokens and API-equivalent cost

- Token coverage: 499/500 selected attempts. Known partial metering remains in the per-case record and is excluded from quote totals.
- Input: 29,471,951; cached: 3,268,736; uncached: 26,203,215; output: 218,409; cache hit: 11.09%.
- Cost coverage: 499/500 selected attempts.
- API-equivalent base: USD 2.7622; reference range: USD 2.7622 to 2.7622.
- Base cost per task (499 measured): USD 0.005535 mean, 0.005389 median, 0.006672 P90.
- [Provider list rates](https://developers.openai.com/api/docs/models/gpt-6-luna), checked 2026-12-12; standard tier.

The base uses short-context rates without cache-write premiums. The range allows for those premiums and unknown long requests. These are list-price estimates for selected attempts, not actual bills or the cost of discarded attempts and restarts. Reasoning, when reported, is already included in output tokens.

## Scope and provenance

This optional 500-case extension is separate from the same-task 200-case website leaderboard. The first 200 public rows are exactly identical to the [published baseline](../v9-paper-seed42-200/results.jsonl). See [execution provenance](provenance.json) for cohort boundaries, pinned source revisions and matched replacements.
