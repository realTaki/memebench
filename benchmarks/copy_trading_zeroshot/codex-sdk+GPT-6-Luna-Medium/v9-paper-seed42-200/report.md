# Copy trading benchmark report

- Configuration: `codex-sdk` · `gpt-6-luna` · `medium` · `subscription_oauth`.
- Evaluator: `077cc43273d842373c1b977b5d48dfd864adcfef`; configuration: `benchmarks/copy_trading/codex-sdk+GPT-6-Luna-Medium/config.json`.
- Cohort: `takiwang/meme-bench` V9; seed 42; paper only: true; 200 scored (200 answers, 0 timeouts).
- Replay: 6/200 followed (3.00%); USD 25.39 invested; USD -4.49 P&L; ROI -17.68%.

## Decision time and tool use

| Metric | Measured cases | Mean | Median | P90 |
| --- | ---: | ---: | ---: | ---: |
| Decision time in seconds (answered only) | 200/200 | 35.85 | 34.72 | 43.98 |
| Time to timeout in seconds | 0/200 | — | — | — |
| MCP calls received | 200/200 | 19.30 | 18.00 | 23.00 |
| Distinct registered MCP tools | 200/200 | 17.89 | 18.00 | 18.00 |

P90 uses nearest rank. Unknown values are excluded, not counted as zero. Timeouts count as no-follow for replay, not as model decisions. Decision time includes model and tool waits, but excludes queue and scoring. MCP counts include rejected call requests that reach the trusted handler; listings, delegations and native tools are excluded.

## Tokens and API-equivalent cost

- Token coverage: 200/200 selected attempts. Known partial metering remains in the per-case record and is excluded from quote totals.
- Input: 48,635,979; cached: 31,364,992; uncached: 17,270,987; output: 250,008; cache hit: 64.49%.
- Cost coverage: 200/200 selected attempts.
- API-equivalent base: USD 2.1658; reference range: USD 2.1658 to 2.1658.
- Base cost per task (200 measured): USD 0.010829 mean, 0.010587 median, 0.013258 P90.
- [Provider list rates](https://developers.openai.com/api/docs/models/gpt-6-luna), checked 2026-12-12; standard tier.

The base uses short-context rates without cache-write premiums. The range allows for those premiums and unknown long requests. These are list-price estimates for selected attempts, not actual bills or the cost of discarded attempts and restarts. Reasoning, when reported, is already included in output tokens.

## Execution provenance

- This is the exact first 200 of a pinned 500-case run. All 200 positions matched the standalone 200-case queue. Original receipts retain count 500.
- Cases 1–5 ran at `d73c187c5fdc1df6af82c47dc811229f5da5c779`, cases 6–200 at `077cc43273d842373c1b977b5d48dfd864adcfef`. All five early runs completed in under 40 seconds, well before the former 297.5-second internal cutoff. The model, prompt, MCP and scoring protocol are unchanged.
- Execution error 60 is replaced by one successful same-configuration attempt. Metering covers selected attempts, not the failed one.

## Same-cohort control

Always copying all 200 trades, with no model calls, deployed $402.46 and returned +$29.17 in replay P&L (7.25% ROI). The control is not a ranked agent.
