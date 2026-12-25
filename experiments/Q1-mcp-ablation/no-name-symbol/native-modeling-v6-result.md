# Q1 Modeling · no-name-symbol · Luna Medium / Simple Agent

**Completed 200/200:** 129 follows (64.5%), +$47.45 realized simulated USD P&L, 28.32% ROI on $167.56 gross capital. This is a restricted-evidence Q1 arm, not a mainline full-evidence ranking result.

| Metric | Original verified full control | No-name-symbol |
| --- | ---: | ---: |
| Scored signals | 200 | 200 |
| Followed | 0 (0%) | 129 (64.5%) |
| Capital | $0.00 | $167.56 |
| Realized P&L | $0.00 | +$47.45 |
| ROI | N/A (zero capital) | 28.32% |

Compared with the [same-roster full control](../../../benchmarks/copy_trading_modeling/native-direct-pnl-v6-dynamic-simple-seed42-200.md), the masked arm switched 129 decisions from no-follow to follow. Canonical paired replay gives +64.5 percentage points follow rate and +$47.45 P&L (paired mint-cluster case-mix 95% interval +$8.45 to +$99.55). With the two largest absolute P&L flip contributions omitted, the descriptive contrast is +$16.65; the primary score always retains all 200 cases. Relative to the [all-follow reference](../../../benchmarks/copy_trading_modeling/all-follow-paper-seed42-200.md), the masked arm earned $6.04 less, avoiding $25.45 of losses while missing $31.49 of gains.

These are observed results from two complete runs with the same ordered signal roster, seed, cutoff, pinned data, v6 prompt, model/Harness, and evaluator scoring. The original full control used executable source `0179fcdb994635e2b2e04d16786197d17fd8f928`; the no-name-symbol Agent source is `2f98d22a4488d1af0f26d61c659ff6701820d66c` and MCP source `74a481614d74e71625f098016a2d5f6afc7e121b`. Provider recovery/logger revisions and actual peer exposure also differ. There is one complete realized run per condition. Neither the paired interval nor the evidence-use pattern establishes a causal effect of hiding name/symbol; the interval measures case-mix uncertainty, not model-repeat variability. The other Q1 arms must be evaluated separately.

## Actual treatment and observations

The pinned Modeling projection was `no-name-symbol`, SHA-256 `b46cc649edc8e5d21759d9ed5b026533d7d751c0a443152a16cecd1ac634d0c9`. Its plan, full evaluator receipt, source and all 200 chronological accepted boundaries were verified by the canonical analyzer.

- Every one of the 200 delivered current signals had explicit null name and symbol.
- Time and block, token and wallet addresses, first-trade amount and unit price, launch timestamp/block/transaction, creator, pool and URI were present across all 200. Hence the model still received the intended non-name information, including possible indirect identity cues. Optional description/social fields happened to be null in these received signals; the mask did not remove them.
- There were 202 Parquet query artifacts: 201 trading and one tokens receipt. The tokens artifact had name and symbol columns but zero rows. This run therefore directly verifies the initial signal mask; it does not demonstrate nonempty named-token/launch rows being cleared. The projection implementation and its offline tests cover those cases.
- The visible session had 1,673 events and 810 matched tool-call/result pairs. Every live signal had a history query and local shell call; all 201 shell exits were zero. One fit history result was unstructured text. All 200 explicit Boolean submissions match the durable ledger. The longest same-decision streak was 13 follows (#96–108). No observed substantive evidence-use gap or final no-answer occurred.

## Execution and metering

Direct native Simple Agent using subscription OAuth, requested and provider-returned exact `gpt-6-luna` Medium, one persistent fit/live session. MCP 2 CPUs/8 GiB and Agent 1 CPU/6 GiB verified, shared-MCP execution. Voluntary fit seal preceded its 1,800-second deadline; the live budget remained 6,000 seconds.

| Measurement | Value |
| --- | ---: |
| Fit | 10.749 s |
| Live | 3215.805 s |
| Fit + live | 3226.553 s |
| Live per signal | 16.079 s |
| Fit + live per signal | 16.133 s |
| HTTP 200 / terminal responses | 808 / 808 |
| HTTP 429 / same-session recovered | 12 / 12 |
| Input / cached input / output tokens | 82,133,332 / 81,934,049 / 33,834 |
| Input-token-weighted cache hit | 99.7574% |
| Maximum measured input per request | 196,862 tokens |
| Base API-equivalent estimated total | $0.85618579 |
| Base API-equivalent estimated cost/signal | 0.428093¢ |

All 12 rate-limit responses recovered in place during live answering. Actual wait 92.906 seconds and outage wall 127.097 seconds are included in measured live duration; none caused a final timeout or no-answer. No Simple context-compaction completion was recorded. The estimate uses [pinned Luna base reference rates](https://github.com/realTaki/memebench/blob/2f98d22a4488d1af0f26d61c659ff6701820d66c/tasks/copy_trading_zeroshot/api_reference_rates.json) (USD per million: uncached input 0.10, cached 0.01, output 0.50). All measured requests fell below the long-context threshold; rejected-request usage and cache-write TTL fees are unobserved. This is a base-equivalent estimate, not a bill.

## Reproducibility

- Q1 Modeling job `copy_trading_modeling-a16932ef3e58`, batch SHA-256 `f4bebe117554314ad7803d02d5443928c675e54fe2cd48d5b79a757146f2a137`.
- Full control job `copy_trading_modeling-0163d0af9a1b`, batch SHA-256 `85c9a039230ca185f5e073dec6c5fbd01212f9602959fc494adcf7281481a13e`. Reused without new inference.
- [Canonical analysis source](https://github.com/realTaki/memebench/blob/ce8829f852ab9689d95ea243f900ebe5a50ab25a/experiments/native_score.py) checked the exact roster file, model identity, projection/source proof, receipts and 200 accepted ledger rows; independent replay and paired aggregate agree.
- [Reviewed aggregate](native-modeling-v6-result.json) includes provenance, aggregate session and masking observations, and full paired sensitivity. Private session messages/query rows/model artifacts are not published. This arm is not a pooled Q1 result and is separate from ZeroShot.
