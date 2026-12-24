# Copy trading benchmark report

- Configuration: `simple-agent` · `gpt-6.2-sol` · `medium` · `subscription_oauth`.
- Source: `077cc43273d842373c1b977b5d48dfd864adcfef`; configuration: `benchmarks/copy_trading/simple-agent+GPT-6.2-Sol-Medium/config.json`.
- Cohort: `takiwang/meme-bench` V9; seed 42; paper only: true; 200 scored (200 answers, 0 timeouts).
- Replay: 27/200 followed (13.50%); USD 62.65 invested; USD 0.63 P&L; ROI 1.00%.

## Decision time and tool use

| Metric | Measured cases | Mean | Median | P90 |
| --- | ---: | ---: | ---: | ---: |
| Decision time in seconds (answered only) | 200/200 | 55.33 | 53.25 | 64.13 |
| Time to timeout in seconds | 0/200 | — | — | — |
| MCP calls received | 200/200 | 18.38 | 18.00 | 19.00 |
| Distinct registered MCP tools | 200/200 | 18.00 | 18.00 | 18.00 |

P90 uses nearest rank. Unknown values are excluded, not counted as zero. Timeouts count as no-follow for replay, not as model decisions. Decision time includes model and tool waits, but excludes queue and scoring. MCP counts include rejected call requests that reach the trusted handler; listings, delegations and native tools are excluded.

## Tokens and API-equivalent cost

- Token coverage: 200/200 selected attempts. Known partial metering remains in the per-case record and is excluded from quote totals.
- Input: 6,845,724; cached: 26,112; uncached: 6,819,612; output: 125,808; cache hit: 0.38%.
- Cost coverage: 200/200 selected attempts.
- API-equivalent base: USD 14.8999; reference range: USD 14.8999 to 14.8999.
- Base cost per task (200 measured): USD 0.074500 mean, 0.068239 median, 0.092932 P90.
- [Provider list rates](https://developers.openai.com/api/docs/models/gpt-6.2-sol), checked 2026-12-12; standard tier.

The base uses short-context rates without cache-write premiums. The range allows for those premiums and unknown long requests. These are list-price estimates for selected attempts, not actual bills or the cost of discarded attempts and restarts. Reasoning, when reported, is already included in output tokens.

## Execution provenance

All 200 issued cases have a valid answer. This result retains the 182 original
answers and uses successful same-protocol replacements for 18 execution errors.
Fourteen of those replacements used an instrumented Simple runner to retain
provider failure diagnostics; it did not change task inputs, MCP tools,
the model, the decision deadline, or scoring. See [provenance](provenance.json)
for the exact selection. Timing and token estimates cover selected attempts
only; discarded attempts are excluded.
