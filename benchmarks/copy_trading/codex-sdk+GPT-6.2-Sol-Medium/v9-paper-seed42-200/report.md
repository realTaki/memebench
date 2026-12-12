# Copy trading benchmark report

- Configuration: `codex-sdk` · `gpt-6.2-sol` · `medium` · `subscription_oauth`.
- Evaluator and original-run pin: `077cc43273d842373c1b977b5d48dfd864adcfef`; configuration: `benchmarks/copy_trading/codex-sdk+GPT-6.2-Sol-Medium/config.json`.
- Cohort: `takiwang/meme-bench` V9; seed 42; paper only: true; 200 scored (200 answers, 0 timeouts).
- Replay: 35/200 followed (17.50%); USD 67.81 invested; USD 14.66 P&L; ROI 21.62%.

## Decision time and tool use

| Metric | Measured cases | Mean | Median | P90 |
| --- | ---: | ---: | ---: | ---: |
| Decision time in seconds (answered only) | 200/200 | 56.62 | 43.30 | 70.89 |
| Time to timeout in seconds | 0/200 | — | — | — |
| MCP calls received | 200/200 | 22.45 | 21.00 | 29.00 |
| Distinct registered MCP tools | 200/200 | 18.00 | 18.00 | 18.00 |

P90 uses nearest rank. Unknown values are excluded, not counted as zero. Timeouts count as no-follow for replay, not as model decisions. Decision time includes model and tool waits, but excludes queue and scoring. MCP counts include rejected call requests that reach the trusted handler; listings, delegations and native tools are excluded.

## Tokens and API-equivalent cost

- Token coverage: 200/200 selected attempts. Known partial metering remains in the per-case record and is excluded from quote totals.
- Input: 65,153,195; cached: 51,183,872; uncached: 13,969,323; output: 283,773; cache hit: 78.56%.
- Cost coverage: 200/200 selected attempts.
- API-equivalent base: USD 35.8948; reference range: USD 35.8948 to 36.0712.
- Base cost per task (200 measured): USD 0.179474 mean, 0.174733 median, 0.232469 P90.
- [Provider list rates](https://developers.openai.com/api/docs/models/gpt-6.2-sol), checked 2026-12-12; standard tier.

The base uses short-context rates without cache-write premiums. The range allows for those premiums and unknown long requests. These are list-price estimates for selected attempts, not actual bills or the cost of discarded attempts and restarts. Reasoning, when reported, is already included in output tokens.

## Timeout recovery

This revised result retains all 155 original answers and uses the first
successful repeat for each of the 45 originally timed-out cases. The roster,
model, prompts, MCP contract, 300-second limit, and replay scorer were unchanged.
See [case-level provenance](provenance.json) for the exact substitution list.
The [timing repair](https://github.com/realTaki/memebench/commit/8ad4657328f011cd0a9910666dae47babd1a6c9e) accepts valid terminal events before the deadline even if
CLI shutdown runs long. The old logs do not establish which original timeouts
were caused by shutdown.

No original answered case was repeated for selection. Three diagnostic controls
were excluded. This is an explicitly repaired run, not a fresh 200-case rerun.
The original result was 21 copies, USD 4.87 P&L, and 10.63% ROI, with 45
timeouts counted as no-follow. The cost and timing above cover the selected
200 attempts only; the discarded timeout attempts are excluded.
