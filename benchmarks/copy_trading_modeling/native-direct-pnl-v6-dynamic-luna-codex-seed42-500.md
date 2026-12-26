# Modeling: Codex × GPT-6 Luna Medium · 500 cases

**Result:** 500/500 explicit accepted decisions, 146 follows (29.2%), 354 skips. Realized P&L **+$53.04** on $248.75 gross capital (21.32% ROI). No timeout or unanswered signal.

| Metric | Current Luna Codex | Same-roster all-follow |
|---|---:|---:|
| Scored cases | 500 | 500 |
| Followed | 146 (29.2%) | 500 (100%) |
| Gross capital | $248.748508 | $1,054.716186 |
| Realized P&L | +$53.035769 | +$67.332856 |
| ROI | 21.3210% | 6.3840% |

Independent task V2 replay matches all 500 evaluator decisions. Skipping avoided 194 losing signals ($120.550371), missed 157 winners ($134.847458), and omitted three flat outcomes. Compared with the [same-roster all-follow reference](all-follow-paper-seed42-500-v2.md), P&L was $14.297087 lower on $805.967677 less gross capital. This is one historical cohort, not evidence of causal superiority or future profitability.

## Native execution, timing and cost

One persistent native Codex SDK Agent, direct subscription OAuth, requested `gpt-6-luna` Medium. Full evidence; shared dataset V1 / task V2, seed 42 chronological 500; fit cap 1,800 s, shared live cap 15,000 s. Progressive point-in-time history, keyset pagination and all 500 accepted time/block boundaries verified. Agent 1 CPU/6 GiB, shared MCP 2 CPUs/8 GiB, resource receipt true.

| Measurement | Actual |
|---|---:|
| Fit voluntarily sealed | 24.051774 s |
| Live phase | 2,197.435607 s |
| Mean live time/task | 4.394871 s |
| Fit + live | 2,221.487380 s |
| Fit + live/task | 4.442975 s |
| Native SDK requested/completed turns | 1 / 1 |
| Input / cached input / output | 4,719,141 / 4,650,560 / 21,592 |
| Input-weighted cache hit | 98.546748% |
| Short-rate reference API-equivalent estimated total | $0.0641597 |
| Estimated task cost | 0.012832¢ |

Pinned Luna reference rates (USD/million uncached $0.10, cached $0.01, output $0.50) applied to the native SDK aggregate yield the base estimate. Individual request lengths, returned provider model identity, HTTP response counts, compaction counts and cache-write TTL are not exposed, so a long-context adjustment cannot be verified. Not actual subscription billing. The native SDK explicitly completed the requested Luna turn with official web search disabled/observed false, no failed, interrupted or missing turns.

## Observed session behavior

The native session trace contains 2,510 matched tool calls/results. In fit: one history query and two local commands. In live: 500 each of current-signal, history-query, market-summary, local command and explicit submit calls. All 502 commands exit zero; no tool-result errors. The 500 submitted booleans and ordinals match the evaluator exactly. The longest identical skip streak is 15. There are 501 retained query files (8,912,982 bytes) and two local work files (2,395 bytes); 498 native command arguments reference the retained Agent-written model script. This is direct evidence of repeated local model use, not a claim about its causal effect on returns. Maximum observed history-query, market-summary and local-command wall times were 17.645, 5.832 and 0.794 s respectively.

## Q2 matched comparison

The formal run exactly matches the registered Codex full-evidence Luna Modeling 500 arm; no additional inference is required. All three native harnesses now have completed the same ordered cohort and task/prompt with full evidence and requested Luna Medium:

| Harness | Followed | Extra live investigation | Capital | P&L |
|---|---:|---:|---:|---:|
| [Simple](native-direct-pnl-v6-dynamic-luna-simple-seed42-500.md) | 1 | 3/500 | $4.00 | +$0.60 |
| [Pi](native-direct-pnl-v6-dynamic-luna-pi-seed42-500.md) | 94 | 302 market summaries; final 198 had no extra tool | $193.44 | +$13.65 |
| Codex | 146 | 500/500 | $248.75 | +$53.04 |

The matching three-way anonymous joint categories are:

| Follow selection | Cases | Counterfactual copied P&L of category |
|---|---:|---:|
| None | 292 | +$11.543151 |
| Codex only | 113 | +$41.536914 |
| Pi only | 62 | +$2.753936 |
| Pi and Codex only | 32 | +$10.894179 |
| Simple and Codex only | 1 | +$0.604676 |

No signal was followed by all three; Simple's sole copy was also followed by Codex. Pi and Codex shared 32 copies. Each harness ran once, with distinct pinned executable sources and overlapping peer conditions. These are descriptive matched results, not an isolated causal effect of the harness, tool usage or compaction.

## Reproduction

- Job `copy_trading_modeling-f0c979dd7831`; [actual pinned source b80bdf0](https://github.com/realTaki/memebench/tree/b80bdf033692ad3d9ba865c4c4deddda9c81fd24); [formal analyzer](https://github.com/realTaki/memebench/blob/067e0a441a44977d3f7a6219bcd60b922e0905a5/experiments/native_score.py).
- Batch SHA-256 `0efe2e2afd9ff2969b82ae89d894fb009c01eacb6778167a526d9a0a1d14b756`; plan `8c07e0880e82c92785852c38c084aca97aad88239f5463bab1602f5dea385e4c`; evaluator `f782627c16506e3b39cef7768a3c96eb986adcd7c79ad5e495e4d73c862c8f89`; ledger `716b3d7872a81f39142cf41a133a89041f4a41a0a125c27819c6752a0dac4f30`; accepted-time receipt `9e69ab00485b16cc31ca7fe10e3d65c5454d75faf173f9fa342f92f5b0dd1df1`; server roster `79a628cca1ec8d96ffca472c66dea8c8c87047d89f31aa227f706c00716e91e2`; admission `a78a4980b96923e6b57fd950da2a8cc487ccd6a68d8c51012055a649cfc42887`; resources `fac107af3dd7c804bf174f793eeedb171fa83c3ac7722c19b63cc95e4faad1cb`.
- [Machine-readable aggregate and verified evidence](native-direct-pnl-v6-dynamic-luna-codex-seed42-500.json). Matching [old 200-case report](native-direct-pnl-v6-dynamic-codex-seed42-200.md) remains archived. No raw decisions or private session text released.
