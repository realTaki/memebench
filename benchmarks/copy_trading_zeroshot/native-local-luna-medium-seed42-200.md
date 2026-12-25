# Historical Copy Trading ZeroShot: Harbor relay v2, Luna Medium (seed 42, 200 cases per harness)

Completed local exploratory comparison, 24 December 2026 (UTC). This historical run used the earlier evaluator-owned model API relay and profit-sign decision prompt; it is not the direct-native revised P&L objective cohort. All three arms had the same exact 200 ordered sample IDs, task release and actual provider-returned model ID gpt-6-luna (server revision not reported). **600/600 timely submitted Boolean answers, with zero final timeouts or no-answers.** Six initial attempts did not produce a verified answer; the successful answers include the recovered attempts, not six extra scored cases. This is a paper-trading local evaluation, not live trading, a hosted Kaggle run, or a leaderboard addition.

## Results

| Harness | Answered | Timeout | No answer | Follow | Gross buy (USD) | Realized P&L (USD) | Return |
|---|---:|---:|---:|---:|---:|---:|---:|
| [Simple](simple-agent+GPT-6-Luna-Medium/native-local-paper-seed42-200/results.json) | 200 | 0 | 0 | 77 | 168.952354 | +6.599927 | +3.9064% |
| [Pi](pi-agent-session+GPT-6-Luna-Medium/native-local-paper-seed42-200/results.json) | 200 | 0 | 0 | 104 | 220.498840 | +3.353444 | +1.5208% |
| [Codex SDK](codex-sdk+GPT-6-Luna-Medium/native-local-paper-seed42-200/results.json) | 200 | 0 | 0 | 109 | 211.108658 | +21.828162 | +10.3398% |

On 24 December, the owner specifically authorized one diagnostic repeat of Codex ordinal 108, which had previously stopped with an unresolved runtime error. The repeat used the same roster, task manifest, model, resource ceilings and 300 s deadline, submitted a timely **false** and passed the native verifier. The owner then directed this verified answer to replace the original no-answer in the completed view above. Codex has 109 follow and 91 intentional no-follow decisions. Replaying the entire 200-case ledger with the pinned scorer produced a byte-identical economic aggregate (the previous unresolved row was also scored $0). The original failed attempt and its actual cost remain separate. This explicit exception is not a general policy of retrying participant failures.

## Model usage and timing

The following tables use the one accepted submitted answer per ordinal, excluding the historical failed attempts. Provider tokens come from unique actual terminal receipts. Cache token hit rate = cached input / reported input; request hit rate = responses with nonzero cache reads. Maximum context is the largest measured single-request input, not cumulative case input. All-attempt costs are reported separately below.

| Harness | Requests | Input tokens | Output tokens | Cached input | Cache token hit | Cache request hit | Max request input | Case input median / p95 / max |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Simple | 2,469 | 14,161,064 | 451,622 | 9,113,991 | 64.36% | 77.44% | 14,573 | 68,070 / 106,525 / 154,482 |
| Pi | 1,901 | 17,563,007 | 285,784 | 13,165,223 | 74.96% | 94.16% | 83,573 | 72,982 / 192,409 / 1,159,491 |
| Codex SDK | 1,976 | 31,400,744 | 311,147 | 25,909,002 | 82.51% | 96.61% | 34,467 | 102,022 / 331,151 / 427,518 |

| Harness | Agent phase mean / median / p95 / max (s) | Full native trial mean / median / p95 / max (s) | Trial-hours sum | Elapsed hours incl. recovery | UTC first → last |
|---|---:|---:|---:|---:|---|
| Simple | 49.89 / 48.44 / 66.67 / 103.06 | 63.03 / 61.31 / 83.73 / 116.57 | 3.501 | 3.992 | 05:46:49 → 09:46:22 |
| Pi | 32.59 / 31.48 / 64.42 / 93.35 | 45.58 / 44.35 / 77.31 / 104.69 | 2.532 | 2.955 | 07:43:09 → 10:40:29 |
| Codex SDK | 34.13 / 28.21 / 58.94 / 73.16 | 46.41 / 40.74 / 70.88 / 88.18 | 2.578 | 2.848 + 0.005 | 10:44:19 → 13:35:14; repeat 20:05:21 → 20:05:38 |

The native Harbor Agent phase is the 300 s answer budget. Preparation and verifier time are outside the answer window and included in full native trial time. All arms used the same 4-vCPU ARM64 local host, with a job-scoped MCP capped at 2 vCPU / 8 GiB and a fresh participant at 1 vCPU / 6 GiB; read-only query artifacts were local, and no cross-case agent state or full dataset was mounted into the participant. Simple and Pi partly overlapped; Codex ran alone. Timing is observational, **not a controlled isolated latency comparison**; model latency and cache state also contribute. Codex elapsed time shows the original run window plus the separate 17.65 s native repeat job, not the hours between them. The repeat Agent phase took 6.215 s, submitting at 6.056 s. Including the original failed #108 as well as its successful repeat, Codex consumed 201 actual trials, 2.595 trial-hours, with mean Agent phase 34.23 s and full native trial 46.49 s.

## Faults and accounting

| Harness | Accepted / consumed attempts | Confirmed infrastructure failures | Unclassified runtime failures | Provider requests in failed attempts | Known input / output tokens in failed attempts | Missing terminal usage |
|---|---:|---:|---:|---:|---:|---:|
| Simple | 200 / 203 | 3 | 0 | 24 | 132,749 / 4,340 | 0 |
| Pi | 200 / 202 | 2 | 0 | 7 | 32,706 / 965 | 2 |
| Codex SDK | 200 / 201 | 0 | 1 | 16 | 241,768 / 2,787 | 0 |

Across the three arms, 600 accepted answers required 606 consumed attempts (six initial failures; 0.99% of attempts). Fault recovery does not imply a failure-free first pass. Counting both accepted and historical failed attempts, actual provider usage was 6,393 requests, at least 63,532,038 input and 1,056,645 output tokens (two Pi failed-terminal usage values were missing). Codex all-attempt totals are 1,992 requests, 31,642,512 input, 313,934 output and 26,110,004 cached input tokens (82.52% cache-token / 96.64% cache-request hit rate).

- Simple: original ordinals 15, 18 and 19 had positively evidenced transport/reader-lifecycle failures; original attempts excluded and separately metered, then each recovered once. Its original raw historical cgroup swap-max measurements remain intact; a hash-bound host no-swap review independently verified the 183-case final segment, including 164 affected receipts.
- Pi: original ordinals 25 and 69 had explicit upstream HTTP 200 response.failed terminals; each recovered once. Two failed-terminal usages were not reported; the known token count is not a complete cost estimate.
- Codex: original ordinal 108 had 16/16 completed HTTP 200 provider responses (241,768 input / 2,787 output, 201,002 cached input), 20/20 closed MCP queries and three successful local reads. It stopped after 54.178 s in the Agent phase (61.306 s full native trial). No sealed Boolean, positive infrastructure cause or native verifier success was established; the earlier adapter lost the exact SDK structural fault code. The one owner-authorized repeat completed with one actual HTTP 200 gpt-6-luna response (10,462 input / 15 output, zero cached input), no additional historical MCP queries, and a verified false. The failure was not reproduced, but the different execution path cannot establish the original cause. The original is excluded from accepted-answer statistics and counted in all-attempt cost/fault statistics. Ordinal 109 was canceled before Agent start and received its first actual attempt in the continuation. [Original 599-answer report](https://github.com/realTaki/memebench/blob/17e370b73e4b1dadd6e8f6abbfe49f0e7121cd35/benchmarks/copy_trading_zeroshot/native-local-luna-medium-seed42-200.md) and [machine-readable reconciled audit](codex-sdk+GPT-6-Luna-Medium/native-local-paper-seed42-200/run-summary.json).

## Local analysis and trajectory evidence

Distinct trial IDs, not command totals. A local read or shell invocation is not proof of numerical modeling. Detailed command collection started with Codex; the original Simple/Pi command arguments, outputs, exit states and exact per-trial computation are unobservable from their retained counts.

| Harness | Distinct trials with local-tool receipt | Native read trials | Native Bash / shell trials | Detailed command trace coverage | Distinct explicit Python trials / successful |
|---|---:|---:|---:|---:|---:|
| Simple | 200/200 | unobservable | 200/200 | not collected | unobservable |
| Pi | 200/200 | 153/200 | 106/200 | not collected | unobservable |
| Codex SDK | 190/200 (actual command trace) | not a separate native type | 190/200 | 200/200 | 12 / 12 |

Among the accepted trials, Codex retained 495 matched command start/end pairs from 190 distinct trials, including 18 explicit Python-shaped commands (1 nonzero exit) and 3 distinct trials with successful explicit statistics/sum-shaped commands. Including the original failed #108, its 201 consumed attempts contained 498 pairs from 191 command-active trials. The 12 nonzero command exits are distinct from benchmark infrastructure failures. The accepted-trial audited MCP page counts were 3,789 / 3,342 / 1,991 for Simple / Pi / Codex. Available dispatch/completion event streams closed 3,530/3,530 in Simple (186/200 trials instrumented), 3,342/3,342 in Pi and 1,991/1,991 in Codex (both 200/200 instrumented). Including the original failed #108, Codex closed 2,011/2,011 across 201 attempts. Earlier Simple event-level detail was not captured; the page audits are retained. Bounded redacted traces omit raw commands, prompts, private argument values and raw outputs; unobserved computation is not zero.

### Matched ordinal examples

- **#9 (all three intentionally returned false).** Simple issued 20 query pages (1,276 returned rows) and four local shell calls; Pi issued 10 pages (110 rows) and eight native reads. Their exact computations are unobservable. Codex issued 25 pages (979 rows) and five commands. One 1,577-byte cat stdout SHA-256 matched two identical wallet-rolling-return query artifacts byte-for-byte. A later wallet Python command shape included JSON, statistics, mean, median and sum (exit 0, 266 bytes output). This confirms acquisition, reading and successful computation, but not which exact file the Python command consumed or its private numeric conclusion.
- **#109 (disagreement).** Simple issued 19 pages and three shell calls, returned false; Pi issued nine pages and eight reads, returned true (−$0.134358 paper P&L). Codex issued 22 pages (1,215 rows), made three successful local reads, a successful coin Python JSON-loop command (3,287 bytes output), then a parent read and submitted false ($0). Evidence-use differences are observed, not proven causal to the decision.
- **#108 (all three final answers false, Codex recovered).** Simple returned false after 17 pages and four shell calls; Pi returned false after 28 pages, eight reads and five Bash calls. Codex originally had 20 closed queries, three successful cat commands and 16 completed provider calls, but no sealed answer. Its single authorized repeat returned false after one model request and no additional historical data queries or local commands. The original runtime cause remains unobservable and the historical usage is retained above.

## Reproduction and provenance

- Exact common ordered roster SHA-256: 8a0d4213a4d455ad7e883f902b3101816e953be36357193aa5abe0f64161cf51. Dataset and task releases: takiwang/memebench v1 and takiwang/memebench-copytrading-task v1 (authorized input access required). [Native entry, isolation, provider path and recovery rules](../../tasks/_harbor/README.md); [task scoring](../../tasks/copy_trading_zeroshot/). No raw dataset, credentials, private sample IDs or per-case decision/trace data are published. Original native receipts remain intact; these hashes bind the audited private evidence.

| Harness | Actual harness version | Original roster source | Execution source lineage | Native / reconciled batch SHA-256 | Decision ledger SHA-256 |
|---|---|---|---|---|---|
| Simple | 1.8.0 | [70e3a43](https://github.com/realTaki/memebench/commit/70e3a43557ef4edca4677a06861105106d81e06d) | [70e3a43](https://github.com/realTaki/memebench/commit/70e3a43557ef4edca4677a06861105106d81e06d), [ac8cd9e](https://github.com/realTaki/memebench/commit/ac8cd9e16bf9cb51ea94fbee7aa33e90a58579a0), [d8008d9](https://github.com/realTaki/memebench/commit/d8008d9763c748f7410ad337855c814348c24370) | 03d61c08f6ef3557562249c5a07ee2359788b7825fe8cf1d44e1d7afd7da27e1 | 1204a8d9d154a7ff782ba911ba5141690e49221d49fdee4f62b180dcad854108 |
| Pi | 1.8.0 | [d8008d9](https://github.com/realTaki/memebench/commit/d8008d9763c748f7410ad337855c814348c24370) | [d8008d9](https://github.com/realTaki/memebench/commit/d8008d9763c748f7410ad337855c814348c24370), [e2ab835](https://github.com/realTaki/memebench/commit/e2ab8351c1e2bfaee2011cee6a83e0c8d48d6686) | a317c3f3e56912176d59dc0af092746ea0f17f1ae85bb586848dac4326d59ef9 | 63a056b23da3137aa6037e406456cb758919c423dc4d4c79ae61c072f13e6a34 |
| Codex SDK | 0.174.0 | [e570c87](https://github.com/realTaki/memebench/commit/e570c875b374b75cf262fcd376c3d6524f4aa93b) | [d87756d](https://github.com/realTaki/memebench/commit/d87756dd0468808a441e6e9b5b01c3287767fa19), [e570c87](https://github.com/realTaki/memebench/commit/e570c875b374b75cf262fcd376c3d6524f4aa93b) | 86112e09910ff32a52f412502545ab1e7f5539e1d1fc8ce6ccf1d25b19449abb | cfc48ec1d10062b5837785aaf58df6e11a1e0fe58c600adca8faebc854c153b4 |

Source boundaries are part of the evidence: early Simple/Pi lack detailed command traces; Codex collected them after the host-only observation/recovery patch. The later structured Codex fault-receipt change improved error visibility and unresolved-outcome accounting, not model prompt, data access, harness strategy or deadline. Original source lineage and receipts remain separately preserved. The later accepted #108 repeat used the same patched d87756d runtime images from the report-only checkout 17e370b. Its private diagnostic receipt SHA-256 is ab8fabe2f77a9d9867ed8e02b3d7c0df01d79a09b812f2cef54e382b3cb63b48. The original Codex native batch SHA-256 was 7330e488bfd6f7b3c14c0995e09e987ff32f398ce96fed6272387463b1ac3f95 and original decision ledger SHA-256 was 50df9c8ad872a0126ddb50679fe18d8e4c7488b54a18b95ae889cb0dbf57ae64; neither was modified. The revised hashes above bind the reconciled completed view.

Historical reproduction is pinned to the original source revisions and runtime described above. The current per-Harness run.sh uses a revised direct-native P&L objective and produces a separate cohort; do not claim that it reproduces this historical comparison. The linked per-arm results.json files are unchanged schema-valid economic aggregates. This is an owner-local native cohort, not independently rerun by an outside reviewer or claimed as a Kaggle-hosted/public leaderboard result. The owner-authorized single #108 repeat is the only additional inference since the original report; all other 599 accepted answers remain unchanged.
