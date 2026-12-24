# Copy trading benchmark report

- Configuration: `pi-agent-session` · `gpt-6.2-sol` · `medium` · `subscription_oauth`.
- Source: `077cc43273d842373c1b977b5d48dfd864adcfef`; configuration: `benchmarks/copy_trading/pi-agent-session+GPT-6.2-Sol-Medium/config.json`.
- Cohort: `takiwang/meme-bench` V9; seed 42; paper only: true; 200 scored (200 answers, 0 timeouts).
- Replay: 40/200 followed (20.00%); USD 93.67 invested; USD 7.63 P&L; ROI 8.15%.

## Decision time and tool use

| Metric | Measured cases | Mean | Median | P90 |
| --- | ---: | ---: | ---: | ---: |
| Decision time in seconds (answered only) | 200/200 | 28.03 | 25.53 | 36.87 |
| Time to timeout in seconds | 0/200 | — | — | — |
| MCP calls received | 200/200 | 18.17 | 18.00 | 19.00 |
| Distinct registered MCP tools | 200/200 | 18.00 | 18.00 | 18.00 |

P90 uses nearest rank. Unknown values are excluded, not counted as zero. Timeouts count as no-follow for replay, not as model decisions. Decision time includes model and tool waits, but excludes queue and scoring. MCP counts include rejected call requests that reach the trusted handler; listings, delegations and native tools are excluded.

## Tokens and API-equivalent cost

- Token coverage: 200/200 selected attempts. Known partial metering remains in the per-case record and is excluded from quote totals.
- Input: 9,369,058; cached: 2,167,552; uncached: 7,201,506; output: 101,454; cache hit: 23.14%.
- Cost coverage: 200/200 selected attempts.
- API-equivalent base: USD 15.6343; reference range: USD 15.6343 to 15.6343.
- Base cost per task (200 measured): USD 0.078172 mean, 0.077404 median, 0.088858 P90.
- [Provider list rates](https://developers.openai.com/api/docs/models/gpt-6.2-sol), checked 2026-12-12; standard tier.

The base uses short-context rates without cache-write premiums. The range allows for those premiums and unknown long requests. These are list-price estimates for selected attempts, not actual bills or the cost of discarded attempts and restarts. Reasoning, when reported, is already included in output tokens.

## Execution provenance

All 200 issued cases have a valid answer. This result retains the 183 original
answers and uses successful same-protocol replacements for 17 execution errors.
Eight of those replacements used an instrumented Pi adapter that records the
provider stream's terminal state; it did not change task inputs, MCP tools,
the model, the decision deadline, or scoring. Case 101 used an earlier
diagnostic revision under the same inputs. See [provenance](provenance.json)
for the exact selection. Timing and token estimates cover selected attempts
only; discarded attempts are excluded.
