# Copy trading benchmark report

- Configuration: `codex-sdk` · `gpt-6-luna` · `medium` · `subscription_oauth`.
- Source: `cb34f593719fd6e2aa91265a8f89a97aed941055`; configuration: `benchmarks/copy_trading/codex-sdk+GPT-6-Luna-Medium/config.json`.
- Cohort: `takiwang/meme-bench` V8; seed 42; paper only: true; 200 scored (200 answers, 0 timeouts).
- Replay: 1/200 followed (0.50%); USD 1.00 invested; USD 0.06 P&L; ROI 5.93%.

## Decision time and tool use

| Metric | Measured cases | Mean | Median | P90 |
| --- | ---: | ---: | ---: | ---: |
| Decision time in seconds (answered only) | 0/200 | — | — | — |
| Time to timeout in seconds | 0/200 | — | — | — |
| MCP calls received | 0/200 | — | — | — |
| Distinct registered MCP tools | 0/200 | — | — | — |

P90 uses nearest rank. Unknown values are excluded, not counted as zero. Timeouts count as no-follow for replay, not as model decisions. Decision time includes model and tool waits, but excludes queue and scoring. MCP counts include rejected call requests that reach the trusted handler; listings, delegations and native tools are excluded.

## Tokens and API-equivalent cost

- Token coverage: 200/200 selected attempts. Known partial metering remains in the per-case record and is excluded from quote totals.
- Input: 48,678,091; cached: 35,666,176; uncached: 13,011,915; output: 249,298; cache hit: 73.27%.
- Cost coverage: 200/200 selected attempts.
- API-equivalent base: USD 1.7825; reference range: USD 1.7825 to 4.2722.
- Base cost per task (200 measured): USD 0.008913 mean, 0.008677 median, 0.010416 P90.
- [Provider list rates](https://developers.openai.com/api/docs/models/gpt-6-luna), checked 2026-12-12; standard tier.

The base uses short-context rates without cache-write premiums. The range allows for those premiums and unknown long requests. These are list-price estimates for selected attempts, not actual bills or the cost of discarded attempts and restarts. Reasoning, when reported, is already included in output tokens.

Historical result: rescored without model calls; evaluator checkout `186d27e3bc275e5b6004fda5de92e638f674ed56`. Decision wall time and server-side MCP counters were not collected in this run. Client trace counts use different meanings across harnesses and were not substituted.
