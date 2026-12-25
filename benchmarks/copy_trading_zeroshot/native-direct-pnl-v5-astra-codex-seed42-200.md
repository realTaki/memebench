# ZeroShot: Codex SDK × GPT-6.3 Astra Medium (native v5)

**Result:** 200/200 explicit completed decisions, 82 follow (41%) and 118 skip. Realized P&L **+$26.49** on $203.46 gross buy capital (13.02% ROI). No timeout, no-answer, rerun or live orders.

| Metric | Current Astra Codex | Same-roster all-follow reference |
|---|---:|---:|
| Scored cases | 200 | 200 |
| Followed | 82 (41%) | 200 (100%) |
| Gross capital | $203.456786 | $402.458056 |
| Realized P&L | +$26.494868 | +$29.171245 |
| ROI | 13.0224% | 7.2483% |

Independent replay matched all 200 native scores and the [deterministic all-follow reference](all-follow-paper-seed42-200.md) on the same ordered cohort. Of 118 skipped signals, 49 would have been profitable and 69 losing; skips avoided $39.139411 in losses and missed $41.815788 in gains. P&L was $2.676377 lower than all-follow, using $199.001270 less capital. These are historical deterministic counterfactuals, not expected future returns.

The current same-roster native Astra observations are [Simple](native-direct-pnl-v5-astra-simple-seed42-200.md) 87 follows, +$24.91, 12.12% ROI; [Pi](native-direct-pnl-v5-astra-pi-seed42-200.md) 92 follows, +$17.14, 7.79% ROI (including three natural timeouts); and Codex 82 follows, +$26.49, 13.02% ROI. These are observed executions with different harnesses, immutable source commits and peer activity, not isolated causal harness effects. The Q3 Astra arm is Simple, not Codex.

## Execution and resource metering

Native Codex SDK, direct subscription OAuth, requested exact `gpt-6.3-astra`, Medium. The SDK exposes the requested model, not independently observed provider-returned identity; the latter remains null. One fresh Harbor Agent per trial, 300-second deadline and point-in-time MCP with initial token metadata, seed 42 / 200 paper-sample cases, full evidence. All selected resource receipts verified Agent 1 CPU/6 GiB, one shared MCP 2 CPUs/8 GiB and swap zero. An overlapping Pi lane shared that MCP before its own terminal event.

| Measurement | Value |
|---|---:|
| Selected native Agent phase total | 10768.453 s |
| Mean Agent phase per task | 53.842 s |
| Median Agent phase per task | 51.445 s |
| Mean accepted submission latency | 53.574 s |
| Native SDK turns requested / completed | 200 / 200 |
| Input / cached input / output tokens | 33,156,699 / 28,689,943 / 221,550 |
| Reported reasoning output tokens | 13,938 |
| Input-token-weighted cache hit | 86.5283% |
| Maximum whole SDK turn aggregate input | 367,551 tokens |
| Maximum individual wire request input | Unobserved |
| Base API-equivalent estimated total | $56.0720252 |
| Base API-equivalent estimated cost/task | 28.036013¢ |

A completed native SDK turn can contain multiple provider requests. Wire-request count, HTTP status/rate limits and individual request lengths are unobserved. A whole-turn aggregate above 272,000 tokens does not establish an individual long-context request. The estimate uses [pinned Astra standard short-context API reference rates](https://github.com/realTaki/memebench/blob/d1e9152fb60a044290f06516937643af13c9cab5/tasks/copy_trading_zeroshot/api_reference_rates.json) (USD per million: uncached input 8.00, cached input 0.40, output 40.00; observed 2026-12-12). Reasoning output is not double-added; possible long-context premiums, rejected-request usage and cache-write TTL are unobserved. This is a base equivalent, not a tariff charge or subscription invoice. All 200 SDK turns requested/completed, without recorded failed/interrupted/missing turns; official web search was disabled in each requested and completed record and none observed web search. Compaction counters were unreported, not zero.

### Shared-resource observations

Three read-only samples match the same physical shared MCP container as every selected trial. At 13:30:28 UTC it used 8,589,676,544 bytes against the 8,589,934,592-byte cap; at the Pi terminal sample 14:17:41 UTC, 7,335,870,464 bytes; at the Codex terminal sample 14:37:29 UTC, 6,521,745,408 bytes. Peak was 8,589,950,976 bytes (tiny accounting overshoot) in all three. Swap and OOM/OOM-kill counters were zero at the three samples. Cumulative memory-limit events were 46,931→87,065→94,771; at Codex terminal full memory pressure was 37.045 s and full I/O pressure 155.495 s cumulative; 2,350 of 89,851 CPU periods (2.62%) were throttled, cumulative throttled time 290.988 s. These indicate measured shared-container pressure but not per-question cause; the samples cannot isolate peer activity, input mix, MCP latency or model behavior.

## Observed evidence use

All 200 explicit native inference Booleans and evaluator receipts match the accepted ledger. All 200 trials used MCP, with 2,665 matched dispatch/begin/completion records in each stage; 514 completed token-history and 372 wallet-history calls. Every trial received query artifacts (1,522 receipts) and performed native local commands (699 matched calls/results). There were 670 exit-zero commands and 29 exit-one commands on 29 distinct trials; sanitized error categories include 27 Traceback, two TypeError, two SyntaxError and one ValueError, nonexclusive. These are participant-local command observations, not infrastructure retry failures. Python-shaped commands appear in 588 calls across all 200 trials; literal private paths are sanitized and cannot be linked exactly to files. 62 trials used OHLCV/candlestick tools (64 calls). The longest equal-decision streak was seven; no trial omitted MCP or local commands. These observed tool-use patterns do not establish private reasoning or model strategy correctness.

## Reproduction

- Job `copy_trading_zeroshot-4e8f9022f13d`, [execution source d1e9152](https://github.com/realTaki/memebench/tree/d1e9152fb60a044290f06516937643af13c9cab5), [actual shared MCP source 7f4726d](https://github.com/realTaki/memebench/tree/7f4726d55d34fc1e7b481d303f9ac233b6d7f209).
- Exact cohort SHA-256 `8a0d4213a4d455ad7e883f902b3101816e953be36357193aa5abe0f64161cf51`; batch SHA-256 `248e673311a457d85db628c30a79812bde46f83cbd4f576ff3b06a9ce62cdb65`; ledger SHA-256 `a4748370a49eb71627745d9be91a0afb33dabf1ce0f1a0a0984460145e77a311`; plan SHA-256 `8c0e71671b2e4862edc0b539f3af96e8244d8a8e0cb7b1117e6619cd79c168ad`.
- [Machine-readable aggregate and evidence commitments](native-direct-pnl-v5-astra-codex-seed42-200.json). The [formal analyzer](../../experiments/native_score.py) and independent canonical replay verified source/profile/roster/prompt/full evidence, requested model and all 200 accepted outcomes. Use the [canonical task and runner](../../tasks/copy_trading_zeroshot/README.md) with authorized V1 data. Raw trading records, private per-case decisions/sessions and credentials are not published.
