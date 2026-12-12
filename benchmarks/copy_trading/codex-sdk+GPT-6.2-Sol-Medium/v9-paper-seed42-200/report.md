# Copy trading benchmark report

- Configuration: `codex-sdk` · `gpt-6.2-sol` · `medium` · `subscription_oauth`.
- Evaluator: `077cc43273d842373c1b977b5d48dfd864adcfef`; configuration: `benchmarks/copy_trading/codex-sdk+GPT-6.2-Sol-Medium/config.json`.
- Cohort: `takiwang/meme-bench` V9; seed 42; paper only: true; 200 scored (155 answers, 45 timeouts).
- Replay: 21/200 followed (10.50%); USD 45.81 invested; USD 4.87 P&L; ROI 10.63%.

## Decision time and tool use

| Metric | Measured cases | Mean | Median | P90 |
| --- | ---: | ---: | ---: | ---: |
| Decision time in seconds (answered only) | 155/200 | 62.45 | 45.95 | 84.61 |
| Time to timeout in seconds | 45/200 | 300.10 | 300.11 | 300.12 |
| MCP calls received | 200/200 | 18.95 | 20.00 | 28.00 |
| Distinct registered MCP tools | 200/200 | 15.21 | 18.00 | 18.00 |

P90 uses nearest rank. Unknown values are excluded, not counted as zero. Timeouts count as no-follow for replay, not as model decisions. Decision time includes model and tool waits, but excludes queue and scoring. MCP counts include rejected call requests that reach the trusted handler; listings, delegations and native tools are excluded.

## Tokens and API-equivalent cost

- Token coverage: 155/200 selected attempts. Known partial metering remains in the per-case record and is excluded from quote totals.
- Input: 50,453,300; cached: 39,356,288; uncached: 11,097,012; output: 219,185; cache hit: 78.01%.
- Cost coverage: 155/200 selected attempts.
- API-equivalent base: USD 28.3215; reference range: USD 28.3215 to 28.4979.
- Base cost per task (155 measured): USD 0.182719 mean, 0.176792 median, 0.233321 P90.
- [Provider list rates](https://developers.openai.com/api/docs/models/gpt-6.2-sol), checked 2026-12-12; standard tier.

The base uses short-context rates without cache-write premiums. The range allows for those premiums and unknown long requests. These are list-price estimates for selected attempts, not actual bills or the cost of discarded attempts and restarts. Reasoning, when reported, is already included in output tokens.

## Execution provenance

- Cases 1–5 and 51 ran at `d73c187c5fdc1df6af82c47dc811229f5da5c779`. They all completed in under 51 seconds, before the former 297.5-second internal cutoff. The rest ran at `077cc43273d842373c1b977b5d48dfd864adcfef` with the 300-second case deadline; all 45 timeouts occurred under this later version.
- The model, prompt, MCP and replay protocol are unchanged. Timeouts are no-follow decisions for replay. They are not silently discarded.
