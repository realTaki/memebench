# Copy trading benchmark report

- Configuration: `codex-sdk` · `step-5` · `medium` · `api_key`.
- Source: `918a4e560ca61cfc9e05fdcf798a7d0af1e6913e`; configuration: `benchmarks/copy_trading/codex-sdk+Step-5-Medium/config.json`.
- Cohort: `takiwang/meme-bench` V9; seed 42; paper only: true; 200 scored (200 answers, 0 timeouts).
- Replay: 69/200 followed (34.50%); USD 153.26 invested; USD 29.66 P&L; ROI 19.35%.

## Decision time and tool use

| Metric | Measured cases | Mean | Median | P90 |
| --- | ---: | ---: | ---: | ---: |
| Decision time in seconds (answered only) | 200/200 | 43.55 | 41.88 | 52.77 |
| Time to timeout in seconds | 0/200 | — | — | — |
| MCP calls received | 200/200 | 18.66 | 18.00 | 21.00 |
| Distinct registered MCP tools | 200/200 | 18.00 | 18.00 | 18.00 |

P90 uses nearest rank. Unknown values are excluded, not counted as zero. Timeouts count as no-follow for replay, not as model decisions. Decision time includes model and tool waits, but excludes queue and scoring. MCP counts include rejected call requests that reach the trusted handler; listings, delegations and native tools are excluded.

## Tokens and API-equivalent cost

- Token coverage: 200/200 selected attempts. Known partial metering remains in the per-case record and is excluded from quote totals.
- Input: 29,479,232; cached: 4,235,520; uncached: 25,243,712; output: 340,250; cache hit: 14.37%.
- Cost coverage: 200/200 selected attempts.
- API-equivalent base: CNY 186.4758; reference range: CNY 186.4758 to 186.4758.
- Base cost per task (200 measured): CNY 0.932379 mean, 0.910729 median, 1.173223 P90.
- [Provider list rates](https://platform.stepfun.com/docs/zh/guides/pricing/details), checked 2026-12-12; standard tier.

The base uses short-context rates without cache-write premiums. The range allows for those premiums and unknown long requests. These are list-price estimates for selected attempts, not actual bills or the cost of discarded attempts and restarts. Reasoning, when reported, is already included in output tokens.


## Retry-inclusive selection

Step-5 was requested via a third-party Responses relay. The returned model ID and server revision were not independently recorded.

This is a completed-decision comparison, not a first-attempt reliability score.
Cases 3, 17, 25, 49, 72, 101 and 196 replace errors with completed attempts.
After earlier recoveries, 199 answers included 69 copies. In case 196 the
wallet specialist gave a decision without the required wallet observation.
This was an agent failure, not a confirmed service outage. An independent
retry with the same case, model, four role prompts, tools and 300-second
deadline returned no-follow. The null response was not scored as a skip.
This adds one answer without changing investment or replay profit.

The base is `918a4e5` (Codex 0.174.0, tolerant citations). From case 72
the runner also uses [the native listing correction](https://github.com/realTaki/memebench/commit/8249788b0eabc3c728b830a2d257bf9182a7f62e):
an empty native listing does not supply evidence. See [provenance](provenance.json)
for the exact revisions. The cost estimate covers selected attempts only,
in CNY, not the full campaign or a USD amount.
