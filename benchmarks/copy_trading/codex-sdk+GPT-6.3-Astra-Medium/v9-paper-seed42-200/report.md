# Copy trading benchmark report

- Configuration: `codex-sdk` · `gpt-6.3-astra` · `medium` · `subscription_oauth`.
- Source: `077cc43273d842373c1b977b5d48dfd864adcfef`; configuration: `benchmarks/copy_trading/codex-sdk+GPT-6.3-Astra-Medium/config.json`.
- Cohort: `takiwang/meme-bench` V9; seed 42; paper only: true; 200 scored (200 answers, 0 timeouts).
- Replay: 50/200 followed (25.00%); USD 121.10 invested; USD 16.81 P&L; ROI 13.88%.

## Decision time and tool use

| Metric | Measured cases | Mean | Median | P90 |
| --- | ---: | ---: | ---: | ---: |
| Decision time in seconds (answered only) | 200/200 | 44.57 | 42.99 | 52.10 |
| Time to timeout in seconds | 0/200 | — | — | — |
| MCP calls received | 200/200 | 22.62 | 21.00 | 28.00 |
| Distinct registered MCP tools | 200/200 | 18.00 | 18.00 | 18.00 |

P90 uses nearest rank. Unknown values are excluded, not counted as zero. Timeouts count as no-follow for replay, not as model decisions. Decision time includes model and tool waits, but excludes queue and scoring. MCP counts include rejected call requests that reach the trusted handler; listings, delegations and native tools are excluded.

## Tokens and API-equivalent cost

- Token coverage: 200/200 selected attempts. Known partial metering remains in the per-case record and is excluded from quote totals.
- Input: 42,235,465; cached: 36,667,264; uncached: 5,568,201; output: 194,169; cache hit: 86.82%.
- Cost coverage: 200/200 selected attempts.
- API-equivalent base: USD 66.9793; reference range: USD 66.9793 to 66.9793.
- Base cost per task (200 measured): USD 0.334896 mean, 0.328146 median, 0.388027 P90.
- [Provider list rates](https://developers.openai.com/api/docs/models/gpt-6.3-astra), checked 2026-12-12; standard tier.

The base uses short-context rates without cache-write premiums. The range allows for those premiums and unknown long requests. These are list-price estimates for selected attempts, not actual bills or the cost of discarded attempts and restarts. Reasoning, when reported, is already included in output tokens.
