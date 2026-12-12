# Copy trading benchmark report

- Configuration: `simple-agent` · `gpt-6.3-astra` · `medium` · `subscription_oauth`.
- Evaluator: `077cc43273d842373c1b977b5d48dfd864adcfef`; configuration: `benchmarks/copy_trading/simple-agent+GPT-6.3-Astra-Medium/config.json`.
- Cohort: `takiwang/meme-bench` V9; seed 42; paper only: true; 200 scored (200 answers, 0 timeouts).
- Replay: 42/200 followed (21.00%); USD 95.32 invested; USD 20.92 P&L; ROI 21.95%.

## Decision time and tool use

| Metric | Measured cases | Mean | Median | P90 |
| --- | ---: | ---: | ---: | ---: |
| Decision time in seconds (answered only) | 200/200 | 59.60 | 58.56 | 66.98 |
| Time to timeout in seconds | 0/200 | — | — | — |
| MCP calls received | 200/200 | 18.61 | 18.00 | 19.00 |
| Distinct registered MCP tools | 200/200 | 18.00 | 18.00 | 18.00 |

P90 uses nearest rank. Unknown values are excluded, not counted as zero. Timeouts count as no-follow for replay, not as model decisions. Decision time includes model and tool waits, but excludes queue and scoring. MCP counts include rejected call requests that reach the trusted handler; listings, delegations and native tools are excluded.

## Tokens and API-equivalent cost

- Token coverage: 200/200 selected attempts. Known partial metering remains in the per-case record and is excluded from quote totals.
- Input: 6,459,220; cached: 32,384; uncached: 6,426,836; output: 120,487; cache hit: 0.50%.
- Cost coverage: 200/200 selected attempts.
- API-equivalent base: USD 56.2471; reference range: USD 56.2471 to 56.2471.
- Base cost per task (200 measured): USD 0.281236 mean, 0.290832 median, 0.328848 P90.
- [Provider list rates](https://developers.openai.com/api/docs/models/gpt-6.3-astra), checked 2026-12-12; standard tier.

The base uses short-context rates without cache-write premiums. The range allows for those premiums and unknown long requests. These are list-price estimates for selected attempts, not actual bills or the cost of discarded attempts and restarts. Reasoning, when reported, is already included in output tokens.

## Execution provenance

- Cases 1–5: `d73c187c5fdc1df6af82c47dc811229f5da5c779`; cases 6–200: `077cc43273d842373c1b977b5d48dfd864adcfef`. The intervening changes do not affect Simple Agent or the shared task. Each original release receipt was validated against its exact commit and case range before scoring.
- Four execution errors (60, 61, 95 and 96) were replaced by one completed same-configuration attempt per case. The original attempts are excluded from the per-case metering and kept separately.

## Matched comparison with Pi and Codex

All three configurations used the same 200 cases and replay economics. There were no selected timeouts. The outlier check below is descriptive, not an alternative ranking.

| Configurations | Agree | Both follow | Left only (net P&L) | Right only (net P&L) | Left minus right | Without largest absolute case contribution |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Simple vs Pi | 177 | 39 | 3 (+5.87 USD) | 20 (+12.56 USD) | -6.69 USD | +3.24 USD |
| Simple vs Codex | 180 | 36 | 6 (+5.33 USD) | 14 (+1.22 USD) | +4.11 USD | +1.14 USD |
| Pi vs Codex | 179 | 44 | 15 (+9.50 USD) | 6 (-1.30 USD) | +10.80 USD | +0.87 USD |

One Pi-only winner contributed USD 9.93 to Pi’s lead over either other configuration. Simple followed the fewest trades and had the highest replay ROI in this cohort. Results do not establish a general ordering across harnesses.
