# Copy Trading Modeling benchmark runs

The [task](../../tasks/copy_trading_modeling/README.md) draws a seeded time split, fits once for up to 30 minutes, then evaluates N chronological signals in a shared 30 × N second live window. One Agent and its local fitted state persist throughout.

| Model (medium) | Simple Agent | Pi Agent Session | Codex SDK |
|---|---|---|---|
| GPT-6-Luna | [run](simple-agent+GPT-6-Luna-Medium/run.sh) | [run](pi-agent-session+GPT-6-Luna-Medium/run.sh) | [run](codex-sdk+GPT-6-Luna-Medium/run.sh) |
| GPT-6.1-Terra | [run](simple-agent+GPT-6.1-Terra-Medium/run.sh) | [run](pi-agent-session+GPT-6.1-Terra-Medium/run.sh) | [run](codex-sdk+GPT-6.1-Terra-Medium/run.sh) |
| GPT-6.2-Sol | [run](simple-agent+GPT-6.2-Sol-Medium/run.sh) | [run](pi-agent-session+GPT-6.2-Sol-Medium/run.sh) | [run](codex-sdk+GPT-6.2-Sol-Medium/run.sh) |
| GPT-6.3-Astra | [run](simple-agent+GPT-6.3-Astra-Medium/run.sh) | [run](pi-agent-session+GPT-6.3-Astra-Medium/run.sh) | [run](codex-sdk+GPT-6.3-Astra-Medium/run.sh) |
| Step-5 (offline only) | [run](simple-agent+Step-5-Medium/run.sh) | [run](pi-agent-session+Step-5-Medium/run.sh) | [run](codex-sdk+Step-5-Medium/run.sh) |

For the official current cohort pass `--seed 42 --size 500 --paper-sample` (use `--no-paper-sample` for all eligible post-cutoff cases); use `--dry-run` to validate the private roster without inference. Historical non-native launch methods have been removed; the current profiles are the same native Harbor task entry. See the [shared Harbor infrastructure](../../tasks/_harbor/README.md) and [Modeling task](../../tasks/copy_trading_modeling/README.md) for data and runtime setup.


## Current Modeling 500 results

| Arm | Scored | Followed | Net P&L | ROI | Evidence |
| --- | ---: | ---: | ---: | ---: | --- |
| Astra-Codex | 500 | 411 | +$73.80 | 8.52% | [Report](native-direct-pnl-v6-dynamic-astra-codex-seed42-500.md) · [Aggregate](native-direct-pnl-v6-dynamic-astra-codex-seed42-500.json) |
| Astra-Pi | 500 | 317 | +$71.08 | 12.87% | [Report](native-direct-pnl-v6-dynamic-astra-pi-seed42-500.md) · [Aggregate](native-direct-pnl-v6-dynamic-astra-pi-seed42-500.json) |
| Astra-Simple | 500 | 374 | +$75.77 | 10.17% | [Report](native-direct-pnl-v6-dynamic-astra-simple-seed42-500.md) · [Aggregate](native-direct-pnl-v6-dynamic-astra-simple-seed42-500.json) |
| Luna-Codex | 500 | 146 | +$53.04 | 21.32% | [Report](native-direct-pnl-v6-dynamic-luna-codex-seed42-500.md) · [Aggregate](native-direct-pnl-v6-dynamic-luna-codex-seed42-500.json) |
| Luna-Pi | 500 | 94 | +$13.65 | 7.06% | [Report](native-direct-pnl-v6-dynamic-luna-pi-seed42-500.md) · [Aggregate](native-direct-pnl-v6-dynamic-luna-pi-seed42-500.json) |
| Luna-Simple | 500 | 1 | +$0.60 | 15.12% | [Report](native-direct-pnl-v6-dynamic-luna-simple-seed42-500.md) · [Aggregate](native-direct-pnl-v6-dynamic-luna-simple-seed42-500.json) |
| Sol-Codex | 500 | 384 | +$54.35 | 7.01% | [Report](native-direct-pnl-v6-dynamic-sol-codex-seed42-500.md) · [Aggregate](native-direct-pnl-v6-dynamic-sol-codex-seed42-500.json) |
| Sol-Pi | 500 | 344 | +$88.43 | 12.11% | [Report](native-direct-pnl-v6-dynamic-sol-pi-seed42-500.md) · [Aggregate](native-direct-pnl-v6-dynamic-sol-pi-seed42-500.json) |
| Sol-Simple | 500 | 400 | +$39.44 | 5.25% | [Report](native-direct-pnl-v6-dynamic-sol-simple-seed42-500.md) · [Aggregate](native-direct-pnl-v6-dynamic-sol-simple-seed42-500.json) |
| Terra-Codex | 500 | 455 | +$62.28 | 6.30% | [Report](native-direct-pnl-v6-dynamic-terra-codex-seed42-500.md) · [Aggregate](native-direct-pnl-v6-dynamic-terra-codex-seed42-500.json) |
| Terra-Pi | 500 | 366 | +$79.87 | 9.89% | [Report](native-direct-pnl-v6-dynamic-terra-pi-seed42-500.md) · [Aggregate](native-direct-pnl-v6-dynamic-terra-pi-seed42-500.json) |
| Terra-Simple | 500 | 361 | +$105.91 | 13.10% | [Report](native-direct-pnl-v6-dynamic-terra-simple-seed42-500.md) · [Aggregate](native-direct-pnl-v6-dynamic-terra-simple-seed42-500.json) |

All use the canonical seed-42/500 chronological cohort, progressive as-of visibility, and verified task V2. The [all-follow baseline](all-follow-paper-seed42-500-v2.md) is a separate economic reference.

## Simple Agent provider fault recovery (new execution source)

The Simple reference loop retries only an unfinished native provider turn, not an accepted `submit_follow`. It keeps the same process, native model, session/cache key, current input and local files. Up to three automatic retries follow the original provider's Retry-After/reset, or bounded 2/4/8 s backoff when no delay is given. Known quota, permission and other permanent refusals stop rather than retrying, changing accounts or using a different model. No partial response is executed as a tool call.

After exhausting automatic retries (or a requested delay longer than 60 s), the process enters an operator hold. An explicit unclassified HTTP-200 SSE error with no Response terminal also enters an immediate operator hold rather than assuming a transient. The operator should check ordinary provider availability before granting one retry; known account, permission, policy, and invalid-request denials do not enter this hold. The request remains unfinished and unmetered if the provider supplied no usage. These waits and retries **consume the unchanged original fit/live budget**. Harbor's outer 1,800 + 30N second Agent timeout remains in force, and the evaluator's remaining phase time may expire sooner. A destroyed process is not resumable by this mechanism. A fit deadline still advances to live as before; a provider reset is not shortened across that phase transition.

For a real running Simple Modeling job, check the host-mounted private `session.jsonl` for the latest `provider_recovery` event with `status=paused`, the process PID, accepted count, phase, and `retry_not_before`. Confirm the named job's exact main container and its Node `/opt/memebench/tasks/copy_trading_modeling/agent/run.mjs` process (`docker top <exact-main-container> -eo pid,args` and `docker exec --user agent <exact-main-container> cat /proc/<container-PID>/cmdline`; the latter must match the logged PID and the native Modeling runner). Only then use the existing Docker management entry to send:

- `docker exec --user agent <exact-main-container> sh -c 'kill -CONT "$1"' sh <verified-container-PID>` to continue the same unfinished request; it will still wait until the provider permits it.
- `docker exec --user agent <exact-main-container> sh -c 'kill -TERM "$1"' sh <verified-container-PID>` to abort that paused run and keep the incomplete private evidence.

Do not send these to a healthy run, restart the container, or change the Agent's answer, input, provider, credentials, or strategy. Resume grants one manual retry; after a manual hold, another unresolved stream failure waits for another operator decision. The session records failures, waiting, pause/resume/abort, retry counts and measured outage duration separately. HTTP/terminal token metering still records actual attempts, including failure; no time is silently credited back. Pi and Codex retain their own native retry behavior.

No-model regression: `node tasks/tests/test_modeling_provider_recovery.mjs` (existing pinned npm dependencies installed). The new Simple runtime source and any actual recovery events must accompany results; earlier completed groups are not rerun merely because this repair landed.
