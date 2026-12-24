# Historical Modeling: direct-native profit-sign condition, seed 42 (200 each)

On 2026-12-24 all 600 decisions were natively submitted, independently scored and resource verified. **This is the completed earlier profit-sign prompt condition, not the revised P&L objective.** It is separate from the earlier evaluator-owned relay condition. All three arms received the same effective task text from the original Modeling prompt (rendered UTF-8 SHA-256 `7a1ea4cc935601019aabac11a0c8510aea4973dbdbb823ffdf6ff7879c98cca8`). The requested model is Luna Medium, with direct native per-Harness provider connections; the Codex SDK exposes requested identity and turn aggregate usage but not returned model revision or wire-request count. This local serial comparison is not a hosted Kaggle result.

All arms used seed 42, size 200, the paper subset, cutoff 2024-10-17T14:43:57.963Z, the same ordered sample-ID SHA-256 `8e47e6f32f31feaaa30f285ad1322a2263e11f29ebb33689490d204d6cce24f2`, 1800 s fit plus 6000 s shared live, Agent 1 vCPU/6 GiB and evaluator 2 vCPU/8 GiB. No final timeouts, no unanswered cases, no verified infrastructure faults. The older prompt's profit-prediction semantics differ from the new paper-aligned P&L objective; do not pool these results.

| Harness | Submitted | Follow | Gross USD | Realized P&L USD | ROI | Fit seconds | Live seconds |
|---|---:|---:|---:|---:|---:|---:|---:|
| simple-agent | 200 | 17 | 18.201994 | +0.876797 | 4.8170% | 36.300 | 811.285 |
| pi-agent-session | 200 | 78 | 118.592613 | +26.974543 | 22.7456% | 39.946 | 2189.499 |
| codex-sdk | 200 | 28 | 32.094269 | +16.301298 | 50.7919% | 71.183 | 933.222 |

| Harness | Observed scope | Units | Input tokens | Output tokens | Cached input tokens | Token cache rate |
|---|---|---:|---:|---:|---:|---:|
| simple-agent | native HTTP terminal | 435 | 14159668 | 9956 | 14098602 | 99.5687% |
| pi-agent-session | native WebSocket terminal | 719 | 55279585 | 47307 | 55143157 | 99.7532% |
| codex-sdk | native SDK turn (one whole session) | 1 | 2639925 | 8998 | 2573687 | 97.4909% |

Native provider meters record different observable units. The Codex turn is not one HTTP request; its per-request hit rate is unavailable. The Simple and Pi wire-level units are not equivalent to Codex aggregate-turn counters. All reported token counts are actual observations, not imputed values.

## Artifact lineage

| Harness | Execution source | Native trial | Batch result SHA-256 | Decision ledger SHA-256 |
|---|---|---|---|---|
| simple-agent | fb90005818778c8c762421381ea0bb994ff52c33 | 473dc843-077b-4fb0-b868-93dddf500048 | c96705520a2ac030daeb670091cc65156e4e039b9a67070de87fbe0c02a9300e | 816797868ed26f05b676f2cb73a68fa3b143116020b05610698650c8272f6cec |
| pi-agent-session | 274127ba3a17a5f75e8248c6db3263c86544d90f | 4be27446-e9bf-45d6-ae9a-4c04850e6472 | 06d5d4218720563f55db104bdcaa21711647015c5a425c23daad2d0e7894a3fb | 1513576339b390e67e31d3dc4e137fcc00e2c67328ddf2cba2fb661215510fc8 |
| codex-sdk | c3bb2a780fda156d4e04b832c86c234ca25fb393 | fc1e3e4f-c45b-44da-9464-f28ba6e6f2dc | 02f0d510071e5c68f8c59cbc01cf60c87aa8526c3a521dcf92bb27aea1934120 | cc6feabb0c497b1a081ec8a1602d176b415935098087070bd1a47a558b4b4b9f |

Each original private ledger and its timing receipt were independently checked for 200 unique matching ordinal/sample identities, submission order, and durable acceptance within the shared deadline. Harbor's separate verifier rewards match the recorded P&L. The raw credentials, model sessions, individual labels and per-case data remain private.

Implementation audit: the prior direct Simple created a local wallet aggregation artifact; the native Codex wrote a local wallet-statistics Python script. Individual strategy differences are genuine observed behavior, not proof that a provider route alone changes outcomes. Before publishing the revised objective, run the new common native P&L condition separately.
