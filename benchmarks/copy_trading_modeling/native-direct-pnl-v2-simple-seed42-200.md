# Modeling: Simple Agent · GPT-6 Luna Medium · P&L v2 (seed 42, 200)

**Verified complete, 2026-12-24.** One persistent native Harbor Agent session submitted all 200 chronological copy-trading decisions under the revised total realized USD P&L objective. The separate evaluator and verifier accepted all decisions. Both native provider and task-instruction consumption were independently verified. This is a historical paper-trading simulation, not actual trading, and uses the existing native subscription login rather than a paid API key or an application relay.

Machine-readable [aggregate and proof hashes](native-direct-pnl-v2-simple-seed42-200.json) accompany this report. The [earlier profit-sign condition](native-direct-profit-sign-seed42-200.md) remains separate and unchanged.

| Metric | Actual |
|---|---:|
| Scored / submitted | 200 / 200 |
| Follow / skip | 0 / 200 |
| Follow rate | 0% |
| Simulated USD invested | $0 |
| Total realized simulated P&L | $0 |
| ROI | Undefined (no investment; JSON `null`) |
| Timeouts / unanswered | 0 / 0 |
| Fit time (early seal) | 27.413137 s |
| Shared live time | 695.968839 s |
| Fit + live | 723.381976 s |
| Time/task, including fit | 3.616910 s |
| Entire Harbor Agent phase | 724.655599 s |

The native trial's Agent phase was 2026-12-24 23:20:59.501647–23:33:04.157246 UTC. Time/task is the actual fit-plus-live duration divided by **all 200** accepted decisions, not the budget or a live-only rate. Preparation and separate verification are outside that metric. The fit limit was 1800 s and the common live limit was 6000 s; the participant sealed fit early and was not forced through the fit deadline.

## Native execution and tokens

| Metric | Actual |
|---|---:|
| Native HTTP requests / completed terminals | 415 / 415 |
| Missing or incomplete terminal receipts | 0 |
| Input tokens | 12,015,999 |
| Cached input tokens | 11,961,452 |
| Uncached input tokens | 54,547 |
| Output tokens | 7,987 |
| Reasoning tokens (included in output) | 118 |
| Weighted input cache hit rate | 99.5460% |
| Requests with nonzero cache reads | 414 / 415 (99.7590%) |
| Largest single-request input | 53,305 tokens |
| Observed Simple context compactions | 0 completed / 0 failed |

The **API-equivalent standard short-context cost estimate** is USD **$0.12906272 total**, or **$0.0006453136/task**: `54,547 × $0.10/M + 11,961,452 × $0.01/M + 7,987 × $0.50/M`. The [official GPT-6 Luna rates](https://developers.openai.com/api/docs/models/gpt-6-luna) were checked on 2026-12-24. No request crossed the 272,000-input-token long-context threshold. Cache-write token quantities were not reported; the estimate excludes unknown cache-write premiums. **This is an API list-price equivalent, not a measured subscription bill or additional API charge.** The successful group consisted of one consumed native Modeling trial; there were no discarded attempts in this group's verified usage. Abandoned earlier prompt versions are not pooled into this result.

Resource receipts show an ARM64 Neoverse-N1 local host with four logical CPUs and zero swap. The Agent had 1 vCPU / 6 GiB and the shared evaluator had 2 vCPU / 8 GiB; kernel cgroup ceilings and zero container swap were verified. The network used direct provider HTTPS and the internal MCP transport, with the selected provider hosts recorded in the aggregate.

The concurrent peer was the **Pi Agent Session ZeroShot** run using GPT-6 Luna Medium. Actual completed peer Agent-phase receipts overlap this Modeling fit for 18.604736 s (1 case) and the live phase for 424.681014 s (22 cases, including a final crossing case). That is 67.87% and 61.02% of the respective Modeling phases. Timing overlap is reconstructed from the final durable evaluator monotonic time/UTC progress anchor and peer Agent intervals, with minor timestamp write latency. These are observed overlap durations, not measurements of contention or a controlled isolated speed comparison. The peer job was still in progress when this report was prepared.

## All-skip anomaly review

All 200 durable submissions were explicit Boolean `false`, not synthesized defaults, parse failures, timeout penalties or unanswered items. The evaluator requires an issued current ordinal, exact matching ordinal, and a Boolean; only an accepted durable submission unlocks the next signal. The native provider returned the exact requested model in every completed receipt. Five observed local shell/Python commands succeeded. Six requested history artifacts contained 201,135 returned rows; all six timestamp-bearing artifacts had data strictly before the seeded cutoff (2024-10-17 14:43:57.963 UTC). The latest returned timestamp was 2024-10-16 18:16:19 UTC. The retained local evidence shows exploratory data reads and an early fit seal; it does not disclose the model's exact private rationale. No evidence of Boolean coercion, submission failure, a provider failure, or future-data leakage was found in the recorded receipts. This does not rule out every unobserved shortcoming, nor does it justify discarding the observed result.

A read-only evaluator-side replay verified that the **same ordered 200-case cohort** contains 100 positive, 99 negative, and one flat hypothetical follow outcome. An earlier, different profit-sign prompt produced 17 follows here (10 positive, 7 negative), $18.201994 invested and +$0.876797 P&L. As a descriptive paired sensitivity, the old-minus-new delta becomes −$0.224652 when omitting the largest absolute flip contribution, and −$0.894104 when omitting the two largest. Both official scores retain all cases. A mechanical always-follow replay on this historical cohort gives +$53.487318 on $333.831474 gross invested; it is an evaluator-only offline comparator, not a model run, benchmark arm, or trading recommendation. Retrospective outcomes were never provided to the Agent.

Interpretation: an anomalously conservative observed decision policy under the new common task, with no identified engineering fall-through. Its exact motivation is unknown. Keep the genuine zero result in the leaderboard and compare against other **same-version** groups as they complete; do not rerun solely because the strategy followed nothing or use post-hoc exclusions to change the primary score.

## Post-run participant archive audit (2026-12-24)

The exact execution image built from `69217e8` also contained four historical ZeroShot aggregate JSON files in the benchmark configuration directories: a prior results summary for Simple, Pi and Codex, plus the Codex run summary. The inspected files contained aggregate economic metrics, model/configuration provenance, timing and usage counts, not individual case labels or outcomes. The retained local-tool receipts show no explicit access to those paths, but they are incomplete and cannot establish that the Agent never read the files. This is potential prior aggregate-result exposure, not evidence that the model used future per-case data.

The participant archive was corrected in [`59ce4d0`](https://github.com/realTaki/memebench/commit/59ce4d00807ff0bf78ca267a71903e1704412ad8); an actual production-Dockerfile qualification inspected 34 benchmark source/profile files, including eight profiles and zero historical result files. The original 200 accepted decisions, scores, timing and raw proof hashes are unchanged. Later runs with the cleaned archive have a different recorded execution input condition; the original all-skip result is not automatically an exact repeat of that condition.

## Reproducibility and evidence

- Execution source: [`69217e8be50943685b4704186349c2994386633c`](https://github.com/realTaki/memebench/commit/69217e8be50943685b4704186349c2994386633c)
- Prompt version: `paper-aligned-copy-pnl-v2`; rendered instruction SHA-256 `87db263e6f308efd91bf0596368f7cb7fa451ff684a7d9abdc96e5e93639d5dc`. It includes sanitized optional examples, not prescribed roles or filled-in sample answers.
- Evaluation protocol: `local-query-artifact-native-direct-pnl-v4`.
- Task: [Copy Trading Modeling](../../tasks/copy_trading_modeling/README.md). Profile: [Simple + GPT-6 Luna Medium](simple-agent+GPT-6-Luna-Medium/config.json).
- Both separately released datasets V1, seed 42, paper-only, 200 ordered signals, cutoff above; ordered sample-ID SHA-256 `8e47e6f32f31feaaa30f285ad1322a2263e11f29ebb33689490d204d6cce24f2`.

| Evidence | SHA-256 |
|---|---|
| Completed batch result | `9845d2471f5b8e0ee29277cb098be93303b093f1a58ebeb45021392d468d2469` |
| Durable decision ledger | `4d748f43359e4cbee3da68aafbb351bc93a58faa44a4e5619a44081af0e3d3f0` |
| Acceptance times ledger | `0a3f1a36eb47be8a70e4498582389bbb96bc44cf7af7a95145f359310ca52a81` |
| Private seeded roster | `e840ccbbb427a25ebca4e649f5c3b15b1803f76cc7aaca265b4cf56aa9f7a0d2` |
| Evaluator result receipt | `9d2e698b931eed9bb6c67c2fea091a7b1cfc17fcfe60e374b50674fbdd32225a` |
| Native trial/verifier | `82231fe9909eff553b70ceeae1e92fc901dc600c31234cffd7e0e2e3fd9f4275` |
| Actual task-consumption receipt | `4f2a1aad964533af250aee6cea8b07cab72116ba0e8d84789c4f465caacae08c` |
| Provider receipt log | `847f5db78e961ec169d91e753cb9d8303916500cd0d60cb9a24ac10e6cfd5b93` |
| Resource receipt | `7d3f9d48b89618be2f77ed0d921dc4679e751fdeb5f427fb232e8c2886ac55d8` |

The native scoring path independently read back the completed source, exact prompt, roster, actual provider identity, accepted count, resource proof and verifier reward. Raw per-case identities, observations, detailed model sessions and credentials are not published. Additional proof hashes are in the aggregate JSON. No old prompt-version results have been overwritten.
