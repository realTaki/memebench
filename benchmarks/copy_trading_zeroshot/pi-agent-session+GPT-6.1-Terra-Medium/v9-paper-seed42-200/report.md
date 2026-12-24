# Copy trading benchmark report

- Configuration: `pi-agent-session` · `gpt-6.1-terra` · `medium` · `subscription_oauth`.
- Source: `254d84b086ede29d741b97cef599230d58b0b24d`; configuration: `benchmarks/copy_trading/pi-agent-session+GPT-6.1-Terra-Medium/config.json`.
- Cohort: `takiwang/meme-bench` V9; seed 42; paper only: true; 200 scored (200 answers, 0 timeouts).
- Replay: 24/200 followed (12.00%); USD 44.72 invested; USD 6.34 P&L; ROI 14.18%.

## Decision time and tool use

| Metric | Measured cases | Mean | Median | P90 |
| --- | ---: | ---: | ---: | ---: |
| Decision time in seconds (answered only) | 200/200 | 18.99 | 18.65 | 23.03 |
| Time to timeout in seconds | 0/200 | — | — | — |
| MCP calls received | 200/200 | 18.00 | 18.00 | 18.00 |
| Distinct registered MCP tools | 200/200 | 18.00 | 18.00 | 18.00 |

P90 uses nearest rank. Unknown values are excluded, not counted as zero. Timeouts count as no-follow for replay, not as model decisions. Decision time includes model and tool waits, but excludes queue and scoring. MCP counts include rejected call requests that reach the trusted handler; listings, delegations and native tools are excluded.

## Tokens and API-equivalent cost

- Token coverage: 200/200 selected attempts. Known partial metering remains in the per-case record and is excluded from quote totals.
- Input: 10,718,314; cached: 1,826,176; uncached: 8,892,138; output: 87,716; cache hit: 17.04%.
- Cost coverage: 200/200 selected attempts.
- API-equivalent base: USD 9.4220; reference range: USD 9.4220 to 9.4220.
- Base cost per task (200 measured): USD 0.047110 mean, 0.047704 median, 0.052615 P90.
- [Provider list rates](https://developers.openai.com/api/docs/models/gpt-6.1-terra), checked 2026-12-13; standard tier.

The base uses short-context rates without cache-write premiums. The range allows for those premiums and unknown long requests. These are list-price estimates for selected attempts, not actual bills or the cost of discarded attempts and restarts. Reasoning, when reported, is already included in output tokens.
