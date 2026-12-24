# Copy trading benchmark report

- Configuration: `pi-agent-session` · `step-5` · `medium` · `api_key`.
- Source: `4b666287f3ee53ca7dab74587279a34d1996ffbc`; configuration: `benchmarks/copy_trading/pi-agent-session+Step-5-Medium/config.json`.
- Cohort: `takiwang/meme-bench` V9; seed 42; paper only: true; 200 scored (200 answers, 0 timeouts).
- Replay: 47/200 followed (23.50%); USD 86.04 invested; USD -0.48 P&L; ROI -0.55%.

## Decision time and tool use

| Metric | Measured cases | Mean | Median | P90 |
| --- | ---: | ---: | ---: | ---: |
| Decision time in seconds (answered only) | 200/200 | 32.35 | 31.75 | 38.43 |
| Time to timeout in seconds | 0/200 | — | — | — |
| MCP calls received | 200/200 | 18.95 | 19.00 | 21.00 |
| Distinct registered MCP tools | 200/200 | 18.00 | 18.00 | 18.00 |

P90 uses nearest rank. Unknown values are excluded, not counted as zero. Timeouts count as no-follow for replay, not as model decisions. Decision time includes model and tool waits, but excludes queue and scoring. MCP counts include rejected call requests that reach the trusted handler; listings, delegations and native tools are excluded.

## Tokens and API-equivalent cost

- Token coverage: 200/200 selected attempts. Known partial metering remains in the per-case record and is excluded from quote totals.
- Input: 19,272,896; cached: 965,120; uncached: 18,307,776; output: 187,177; cache hit: 5.01%.
- Cost coverage: 200/200 selected attempts.
- API-equivalent base: CNY 132.5736; reference range: CNY 132.5736 to 132.5736.
- Base cost per task (200 measured): CNY 0.662868 mean, 0.630685 median, 0.903266 P90.
- [Provider list rates](https://platform.stepfun.com/docs/zh/guides/pricing/details), checked 2026-12-12; standard tier.

The base uses short-context rates without cache-write premiums. The range allows for those premiums and unknown long requests. These are list-price estimates for selected attempts, not actual bills or the cost of discarded attempts and restarts. Reasoning, when reported, is already included in output tokens.

## Execution provenance

- Step-5 was requested via a third-party Responses relay. The returned model ID and server revision were not independently recorded.
- All 200 cases used the same pinned public code, paper queue, 300-second case deadline and serial MCP relay. The first attempt at case 76 returned HTTP 503 before an answer. Its usage is unknown. Cases 10, 138 and 161 encountered execution errors at the Pi tool-error check.
- Each of those four cases was run once more with the same configuration. Only the first successful answers were selected. No missing answer was imputed. Cost and latency summaries cover selected attempts, not failed attempts.

## Same-cohort control

Always copying all 200 trades, with no model calls, deployed $402.46 and returned +$29.17 in replay P&L (7.25% ROI). The control is not a ranked agent.
