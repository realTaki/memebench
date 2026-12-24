# Copy trading benchmark report

- Configuration: `pi-agent-session` · `gpt-6-luna` · `medium` · `subscription_oauth`.
- Evaluator: `077cc43273d842373c1b977b5d48dfd864adcfef`; configuration: `benchmarks/copy_trading/pi-agent-session+GPT-6-Luna-Medium/config.json`.
- Cohort: `takiwang/meme-bench` V9; seed 42; paper only: true; 200 scored (200 answers, 0 timeouts).
- Replay: 4/200 followed (2.00%); USD 6.66 invested; USD 0.31 P&L; ROI 4.68%.

## Decision time and tool use

| Metric | Measured cases | Mean | Median | P90 |
| --- | ---: | ---: | ---: | ---: |
| Decision time in seconds (answered only) | 200/200 | 17.25 | 16.29 | 22.04 |
| Time to timeout in seconds | 0/200 | — | — | — |
| MCP calls received | 200/200 | 18.14 | 18.00 | 19.00 |
| Distinct registered MCP tools | 200/200 | 17.98 | 18.00 | 18.00 |

P90 uses nearest rank. Unknown values are excluded, not counted as zero. Timeouts count as no-follow for replay, not as model decisions. Decision time includes model and tool waits, but excludes queue and scoring. MCP counts include rejected call requests that reach the trusted handler; listings, delegations and native tools are excluded.

## Tokens and API-equivalent cost

- Token coverage: 200/200 selected attempts. Known partial metering remains in the per-case record and is excluded from quote totals.
- Input: 11,786,503; cached: 1,382,784; uncached: 10,403,719; output: 87,215; cache hit: 11.73%.
- Cost coverage: 200/200 selected attempts.
- API-equivalent base: USD 1.0978; reference range: USD 1.0978 to 1.0978.
- Base cost per task (200 measured): USD 0.005489 mean, 0.005314 median, 0.006647 P90.
- [Provider list rates](https://developers.openai.com/api/docs/models/gpt-6-luna), checked 2026-12-12; standard tier.

The base uses short-context rates without cache-write premiums. The range allows for those premiums and unknown long requests. These are list-price estimates for selected attempts, not actual bills or the cost of discarded attempts and restarts. Reasoning, when reported, is already included in output tokens.

## Execution provenance

- This is the exact first 200 of a pinned 500-case run. All 200 positions matched the standalone 200-case queue. Original receipts retain count 500.
- Cases 1–5 ran at `d73c187c5fdc1df6af82c47dc811229f5da5c779`, cases 6–200 at `077cc43273d842373c1b977b5d48dfd864adcfef`. Each of the five early runs needed at most nine model requests in total, below the former 64-per-role guard. The model, prompt, MCP and scoring protocol are unchanged.
- Execution error 183 is replaced by one successful same-configuration attempt. Metering covers selected attempts, not the failed one.

## Same-cohort control

Always copying all 200 trades, with no model calls, deployed $402.46 and returned +$29.17 in replay P&L (7.25% ROI). The control is not a ranked agent.
