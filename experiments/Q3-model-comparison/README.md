# Q3: Does model choice change the follow rate?

Compare GPT-6 Luna, GPT-6.2 Sol and GPT-6.3 Astra, all at Medium.
Keep the Simple agent, revised task prompts and the full set of 18 point-in-time
MCP tools fixed. Use the same [pinned](../../tasks/copy_trading_zeroshot/README.md#release-check) paper-only queue, seed 42, 200 cases, a
300-second case budget and the same personal subscription OAuth login.
No web search. Q1 changes the evidence; Q3 leaves it intact.

| Arm | Exact model | Reasoning |
| --- | --- | --- |
| `luna` | `gpt-6-luna` | Medium |
| `sol` | `gpt-6.2-sol` | Medium |
| `astra` | `gpt-6.3-astra` | Medium |

## Current native readiness

Luna Simple is the only qualified native local provider route for this
three-model design. Its reviewed 200-case native baseline follows 77/200
(38.5%); do not compare it directly to the historical V9 Sol/Astra scores.
Sol and Astra have registered experiment profiles, but their live entry
points fail until the exact models are qualified through the native
subscription relay. They may run a structural --dry-run without verifying a
model response. No legacy adapter fallback or model substitution is allowed.

```sh
cd experiments/Q3-model-comparison
./luna/run.sh --shared /path/to/shared-v1 --examples /path/to/examples-v1 --dry-run
./sol/run.sh --shared /path/to/shared-v1 --examples /path/to/examples-v1 --dry-run
./astra/run.sh --shared /path/to/shared-v1 --examples /path/to/examples-v1 --dry-run
```

For live qualification, the existing native runner, Harbor Agent dispatcher
and participant config must accept an exact allowlisted model, propagate it
to the participant and evaluator relay, validate each request model/effort
and record every actual provider-returned model. Current Luna checks are
fixed in `tasks/_harbor/run.py`, `provider.py`, `harbor_agent.py`,
`participant.py` and ZeroShot reconciliation. Implement that qualified
configuration-specific route, not a generic provider bypass or a reused Luna
result with changed labels. Keep OAuth and identical evidence, images,
resource ceilings, Harbor version, roster and 300-second budget; then run
Sol/Astra and a comparable Luna control. No new provider calls are authorized
by this migration. The existing historical scorer and result do not represent native
receipts.

## Historical matched V9 results (not Harbor)

The original three-model comparison covers the same 200 paper cases in each
arm. It reuses verified Simple leaderboard submissions; there were no model
calls for this analysis. Terra was added later and is outside this comparison.

| Model · Medium | Followed | Capital | Replay P&L | ROI |
| --- | ---: | ---: | ---: | ---: |
| Luna | 18/200 (9%) | $53.10 | $+2.16 | 4.06% |
| Sol | 27/200 (13.5%) | $62.65 | $+0.63 | 1.00% |
| Astra | 42/200 (21%) | $95.32 | $+20.92 | 21.95% |

Follow rate rose across Luna, Sol and Astra on this cohort. Astra followed
12 percentage points more often than Luna (95% mint-cluster interval
+5.58 to +18.45 pp); Sol minus Luna was +4.5 pp (−0.51 to +9.74 pp).
This is a result for these model configurations, not a general relationship
between capability and trading behavior.

The three pairwise P&L intervals include zero. Astra's observed +$18.77
advantage over Luna is concentrated: excluding the two largest positive
per-case contributions in a post hoc sensitivity makes the contrast −$0.47.
This sensitivity does not change official scores.

[Results and paired intervals](results.json) use 10,000 shared bootstrap draws
over 183 token mints, seed 42. The unadjusted intervals measure case-mix
uncertainty, not repeated model-run variability. Execution windows differed.
The published selections use 1 Luna, 18 Sol and 4 Astra same-protocol repairs;
all 600 selected decisions answered. This analysis is not an uncorrected
reliability comparison. The JSON links each result and its source provenance.
