# Copy trading benchmark report

- Configuration: `codex-sdk` · `gpt-6.1-terra` · `medium` · `subscription_oauth`.
- Source: `254d84b086ede29d741b97cef599230d58b0b24d`; configuration: `benchmarks/copy_trading/codex-sdk+GPT-6.1-Terra-Medium/config.json`.
- Cohort: `takiwang/meme-bench` V9; seed 42; paper only: true; 200 scored (200 answers, 0 timeouts).
- Replay: 40/200 followed (20.00%); USD 77.57 invested; USD 20.02 P&L; ROI 25.81%.

## Decision time and tool use

| Metric | Measured cases | Mean | Median | P90 |
| --- | ---: | ---: | ---: | ---: |
| Decision time in seconds (answered only) | 200/200 | 27.58 | 27.42 | 31.75 |
| Time to timeout in seconds | 0/200 | — | — | — |
| MCP calls received | 200/200 | 19.44 | 18.00 | 24.00 |
| Distinct registered MCP tools | 200/200 | 17.81 | 18.00 | 18.00 |

P90 uses nearest rank. Unknown values are excluded, not counted as zero. Timeouts count as no-follow for replay, not as model decisions. Decision time includes model and tool waits, but excludes queue and scoring. MCP counts include rejected call requests that reach the trusted handler; listings, delegations and native tools are excluded.

## Tokens and API-equivalent cost

- Token coverage: 200/200 selected attempts. Known partial metering remains in the per-case record and is excluded from quote totals.
- Input: 48,299,371; cached: 37,472,000; uncached: 10,827,371; output: 179,796; cache hit: 77.58%.
- Cost coverage: 200/200 selected attempts.
- API-equivalent base: USD 13.6000; reference range: USD 13.6000 to 13.6000.
- Base cost per task (200 measured): USD 0.068000 mean, 0.068348 median, 0.076027 P90.
- [Provider list rates](https://developers.openai.com/api/docs/models/gpt-6.1-terra), checked 2026-12-13; standard tier.

The base uses short-context rates without cache-write premiums. The range allows for those premiums and unknown long requests. These are list-price estimates for selected attempts, not actual bills or the cost of discarded attempts and restarts. Reasoning, when reported, is already included in output tokens.
