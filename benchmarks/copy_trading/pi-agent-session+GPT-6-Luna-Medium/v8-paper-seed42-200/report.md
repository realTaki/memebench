# Copy trading benchmark report

- Configuration: `pi-agent-session` · `gpt-6-luna` · `medium` · `subscription_oauth`.
- Source: `cb34f593719fd6e2aa91265a8f89a97aed941055`; configuration: `benchmarks/copy_trading/pi-agent-session+GPT-6-Luna-Medium/config.json`.
- Cohort: `takiwang/meme-bench` V8; seed 42; paper only: true; 200 scored (200 answers, 0 timeouts).
- Replay: 3/200 followed (1.50%); USD 3.00 invested; USD -0.23 P&L; ROI -7.55%.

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
- Input: 11,757,443; cached: 1,928,448; uncached: 9,828,995; output: 87,045; cache hit: 16.40%.
- Cost coverage: 200/200 selected attempts.
- API-equivalent base: USD 1.0457; reference range: USD 1.0457 to 2.5201.
- Base cost per task (200 measured): USD 0.005229 mean, 0.005041 median, 0.006294 P90.
- [Provider list rates](https://developers.openai.com/api/docs/models/gpt-6-luna), checked 2026-12-12; standard tier.

The base uses short-context rates without cache-write premiums. The range allows for those premiums and unknown long requests. These are list-price estimates for selected attempts, not actual bills or the cost of discarded attempts and restarts. Reasoning, when reported, is already included in output tokens.

Historical result: rescored without model calls; evaluator checkout `186d27e3bc275e5b6004fda5de92e638f674ed56`. Decision wall time and server-side MCP counters were not collected in this run. Client trace counts use different meanings across harnesses and were not substituted.
