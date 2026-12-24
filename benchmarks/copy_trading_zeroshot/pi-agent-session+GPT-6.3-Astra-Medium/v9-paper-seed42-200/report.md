# Copy trading benchmark report

- Configuration: `pi-agent-session` · `gpt-6.3-astra` · `medium` · `subscription_oauth`.
- Source: `077cc43273d842373c1b977b5d48dfd864adcfef`; configuration: `benchmarks/copy_trading/pi-agent-session+GPT-6.3-Astra-Medium/config.json`.
- Cohort: `takiwang/meme-bench` V9; seed 42; paper only: true; 200 scored (200 answers, 0 timeouts).
- Replay: 59/200 followed (29.50%); USD 131.36 invested; USD 27.61 P&L; ROI 21.02%.

## Decision time and tool use

| Metric | Measured cases | Mean | Median | P90 |
| --- | ---: | ---: | ---: | ---: |
| Decision time in seconds (answered only) | 200/200 | 33.01 | 32.57 | 38.42 |
| Time to timeout in seconds | 0/200 | — | — | — |
| MCP calls received | 200/200 | 19.02 | 19.00 | 20.00 |
| Distinct registered MCP tools | 200/200 | 17.84 | 18.00 | 18.00 |

P90 uses nearest rank. Unknown values are excluded, not counted as zero. Timeouts count as no-follow for replay, not as model decisions. Decision time includes model and tool waits, but excludes queue and scoring. MCP counts include rejected call requests that reach the trusted handler; listings, delegations and native tools are excluded.

## Tokens and API-equivalent cost

- Token coverage: 200/200 selected attempts. Known partial metering remains in the per-case record and is excluded from quote totals.
- Input: 8,862,455; cached: 4,147,200; uncached: 4,715,255; output: 104,843; cache hit: 46.80%.
- Cost coverage: 200/200 selected attempts.
- API-equivalent base: USD 43.5746; reference range: USD 43.5746 to 43.5746.
- Base cost per task (200 measured): USD 0.217873 mean, 0.214371 median, 0.247914 P90.
- [Provider list rates](https://developers.openai.com/api/docs/models/gpt-6.3-astra), checked 2026-12-12; standard tier.

The base uses short-context rates without cache-write premiums. The range allows for those premiums and unknown long requests. These are list-price estimates for selected attempts, not actual bills or the cost of discarded attempts and restarts. Reasoning, when reported, is already included in output tokens.

## Run provenance

The 200 cases use the same pinned prompts, point-in-time tools, and 300-second decision deadline. Pi used the original serial MCP relay at this revision. Cases 6 and 112 are same-configuration replacements for execution errors. Private attempts were not included in the cost estimate.
