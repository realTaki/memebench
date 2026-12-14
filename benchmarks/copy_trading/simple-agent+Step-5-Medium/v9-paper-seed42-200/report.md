# Copy trading benchmark report

- Configuration: `simple-agent` · `step-5` · `medium` · `api_key`.
- Source: `40255ee4a314c965bde5016be90c3dfdb810b785`; configuration: `benchmarks/copy_trading/simple-agent+Step-5-Medium/config.json`.
- Cohort: `takiwang/meme-bench` V9; seed 42; paper only: true; 200 scored (200 answers, 0 timeouts).
- Replay: 8/200 followed (4.00%); USD 8.00 invested; USD 14.04 P&L; ROI 175.52%.

## Decision time and tool use

| Metric | Measured cases | Mean | Median | P90 |
| --- | ---: | ---: | ---: | ---: |
| Decision time in seconds (answered only) | 200/200 | 52.29 | 51.48 | 61.26 |
| Time to timeout in seconds | 0/200 | — | — | — |
| MCP calls received | 200/200 | 19.98 | 20.00 | 22.00 |
| Distinct registered MCP tools | 200/200 | 18.00 | 18.00 | 18.00 |

P90 uses nearest rank. Unknown values are excluded, not counted as zero. Timeouts count as no-follow for replay, not as model decisions. Decision time includes model and tool waits, but excludes queue and scoring. MCP counts include rejected call requests that reach the trusted handler; listings, delegations and native tools are excluded.

## Tokens and API-equivalent cost

- Token coverage: 200/200 selected attempts. Known partial metering remains in the per-case record and is excluded from quote totals.
- Input: 18,308,029; cached: 1,599,488; uncached: 16,708,541; output: 311,278; cache hit: 8.74%.
- Cost coverage: 200/200 selected attempts.
- API-equivalent base: CNY 124.3050; reference range: CNY 124.3050 to 124.3050.
- Base cost per task (200 measured): CNY 0.621525 mean, 0.606750 median, 0.904417 P90.
- [Provider list rates](https://platform.stepfun.com/docs/zh/guides/pricing/details), checked 2026-12-12; standard tier.

The base uses short-context rates without cache-write premiums. The range allows for those premiums and unknown long requests. These are list-price estimates for selected attempts, not actual bills or the cost of discarded attempts and restarts. Reasoning, when reported, is already included in output tokens.

## Execution provenance

This is a retry-inclusive score, not a single uninterrupted run. All 200 cases share the same paper-only queue and 300-second deadline.

- The evaluator and primary run use `40255ee`. Case #71 was retried after HTTP 503. Case #97 reuses its completed run under this exact configuration.
- Cases #105, #169, #187 each received one same-version retry after the specialist handoff failed JSON parsing.
- Cases #19, #26, #168, #193 each received one retry on `3a3331c`, which returns a structured integer-argument error to the model instead of aborting. This changes how invalid arguments are handled.
- [Provenance](provenance.json) records the source commits and scoring projection. Costs and time above cover the selected attempts only. No completed decision was replaced based on its economic outcome.
