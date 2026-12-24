# Copy trading benchmark report

- Configuration: `simple-agent` · `gpt-6-luna` · `medium` · `subscription_oauth`.
- Source: `d73c187c5fdc1df6af82c47dc811229f5da5c779`; configuration: `benchmarks/copy_trading/simple-agent+GPT-6-Luna-Medium/config.json`.
- Cohort: `takiwang/meme-bench` V9; seed 42; paper only: true; 200 scored (200 answers, 0 timeouts).
- Replay: 18/200 followed (9.00%); USD 53.10 invested; USD 2.16 P&L; ROI 4.06%.

## Decision time and tool use

| Metric | Measured cases | Mean | Median | P90 |
| --- | ---: | ---: | ---: | ---: |
| Decision time in seconds (answered only) | 200/200 | 46.44 | 44.95 | 52.79 |
| Time to timeout in seconds | 0/200 | — | — | — |
| MCP calls received | 200/200 | 18.46 | 18.00 | 20.00 |
| Distinct registered MCP tools | 200/200 | 17.98 | 18.00 | 18.00 |

P90 uses nearest rank. Unknown values are excluded, not counted as zero. Timeouts count as no-follow for replay, not as model decisions. Decision time includes model and tool waits, but excludes queue and scoring. MCP counts include rejected call requests that reach the trusted handler; listings, delegations and native tools are excluded.

## Tokens and API-equivalent cost

- Token coverage: 200/200 selected attempts. Known partial metering remains in the per-case record and is excluded from quote totals.
- Input: 9,609,241; cached: 95,232; uncached: 9,514,009; output: 122,671; cache hit: 0.99%.
- Cost coverage: 200/200 selected attempts.
- API-equivalent base: USD 1.0137; reference range: USD 1.0137 to 1.0137.
- Base cost per task (200 measured): USD 0.005068 mean, 0.004354 median, 0.007038 P90.
- [Provider list rates](https://developers.openai.com/api/docs/models/gpt-6-luna), checked 2026-12-12; standard tier.

The base uses short-context rates without cache-write premiums. The range allows for those premiums and unknown long requests. These are list-price estimates for selected attempts, not actual bills or the cost of discarded attempts and restarts. Reasoning, when reported, is already included in output tokens.

For the Codex subscription run, the reference rate is the corresponding public GPT-6 Luna API list rate.

## Execution provenance

- Reused the exact 200-case full-tool control from the Q1 MCP ablation. The Simple Agent, Luna Medium, V9 paper-only seed-42 queue and 300-second case deadline match this benchmark entry.
- Case 51 uses one successful same-protocol replacement. The failed attempt was kept in the private ledger and excluded from selected-attempt token and time aggregates.

## Same-cohort control

Copying all 200 trades deployed $402.46 and returned +$29.17 in replay P&L (7.25% ROI). It is not a ranked agent.
