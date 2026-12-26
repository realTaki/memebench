# Modeling: Codex SDK × GPT-6.3 Astra Medium · 500 cases

**Result:** 500/500 explicit accepted decisions, 411 follows (82.2%), 89 skips. Realized P&L **+$73.80** on $865.94 gross capital (8.52% ROI). No timeout or unanswered signal.

| Metric | Current Astra Codex | Same-roster all-follow |
|---|---:|---:|
| Scored cases | 500 | 500 |
| Followed | 411 (82.2%) | 500 (100%) |
| Gross capital | $865.938052 | $1,054.716186 |
| Realized P&L | +$73.798067 | +$67.332856 |
| ROI | 8.5223% | 6.3840% |

Independent V2 replay matches all evaluator decisions. Skips avoided 55 losing signals ($37.632672), missed 34 winners ($31.167461), and omitted no flat outcomes. The observed P&L advantage over the [same-roster all-follow reference](all-follow-paper-seed42-500-v2.md) was +$6.465211 with $188.778134 less gross capital. This is one matched historical cohort, not a causal result.

## Native run

One persistent native Codex SDK thread with direct subscription OAuth, requested `gpt-6.3-astra` Medium. Full evidence, shared dataset V1 / task V2, seed 42 chronological 500, fit cap 1,800 s and shared live cap 15,000 s. Progressive point-in-time history and keyset pagination; all 500 accepted time/block boundaries match the server-issued roster. Agent 1 CPU/6 GiB, shared MCP 2 CPUs/8 GiB; resource receipt verifies caps. Official native web search disabled and observed false.

| Measurement | Actual |
|---|---:|
| Fit voluntarily sealed | 380.537460 s |
| Live | 718.093096 s |
| Mean live time/task | 1.436186 s |
| Fit + live/task | 2.197261 s |
| Native SDK requested/completed turns | 1 / 1 |
| Aggregate input / cached input / output | 2,518,950 / 2,472,769 / 10,726 |
| Input-weighted cache hit | 98.166657% |
| Aggregate reasoning tokens | 1,070 |
| Base API-equivalent estimate | $1.7875956 |
| Base API-equivalent task cost | 0.357519¢ |

Pinned Astra reference rates (USD per million uncached $8, cached $0.40, output $40) estimate base API equivalents, not bills. The SDK exposes a whole-turn token aggregate, **not** individual wire requests, returned model identity, HTTP status, rate-limit counts or maximum per-request input. Zero observed incomplete native turns; no fabricated HTTP or cache-write fees.

## Evidence use

The private trace contains 2,100 tool starts and 2,098 matched results. Each of 500 signals had a current-signal call, two history queries and one explicit submit; an additional 19 history queries occurred during fit (total 1,019). Output contains 1,019 query files (482,237,296 bytes) and 86 local work files (815,044,780 bytes). 71 command starts: 44 fit, five live, 22 post-completion; seven nonzero fit exits (five code 1, one code 2, one code 143) and two command starts with no matching terminal record (one fit, one live). Their status is unknown; the run nevertheless completed 500 submissions and the native SDK turn. All actual selected decisions match the evaluator. The recorded behavior does not establish causation.

## Reproduction

- Job `copy_trading_modeling-011ecfe637ad`; [actual pinned source 3a95dcb](https://github.com/realTaki/memebench/tree/3a95dcb7b8467f31076c69245d1677a66a5bd9c6); [formal analyzer](https://github.com/realTaki/memebench/blob/40f7803959b83819f3ee91e3fb748cced7ac5745/experiments/native_score.py).
- Batch SHA-256 `cdc117917a4ce5ac210a3423a1ee5caef6b467c88ae047d676c5452802f6db10`; plan `69c35da9e55e3874641a29d9526604fcded28515b36dbb0045dd6c2e99f8999c`; evaluator `7967390c0ac88e0c44f34ff93f6de9539fbdb0e507901bbddce89fc341c35961`; decision ledger `d72585e294bd5f47e11b52655a8853d44f942b3382fa9dc3dc275cd321348468`; accepted-time receipt `6de6b0fad953762ddafb4396cd5491162c1a21fc1abb5f972a17ac9a3bd615c7`; server roster `ad5c8d1b9def5baf992630f718e307eb108a59caed5dde1981df8c7f97b57d22`; admission `f780481db4f96fcc3987ac2c37c463792fc24b492a6ce52e43bb8919c9537709`; resource `ce0366f324a424598c5b33619a7f40d378cc0bc4f732c7e3d5e1c6ccd475b971`.
- [Machine-readable aggregate and verified evidence](native-direct-pnl-v6-dynamic-astra-codex-seed42-500.json). This current 500-case result replaces the matching [old 200-case chart point](native-direct-pnl-v6-dynamic-astra-codex-seed42-200.md); the historical report remains available. No raw decisions or private session text is released.
