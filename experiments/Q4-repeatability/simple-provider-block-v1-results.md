# Q4 · Simple + Luna Medium · prospective provider-block v1 results

**All three registered prospective outcome slots are independently verified.** Q4 has 15 strict original-policy repetitions and three fresh prospective-policy repetitions (all 18 allocated slots filled). The original and prospective results are different outcome-policy strata; there is no pooled Simple three-repeat estimate.

The [prelaunch policy and queue](provider-block-v1-plan.md) records why the new stratum was needed. Under the revised ZeroShot policy, only a positively verified explicit provider block is consumed as no-answer/no trade and reported separately, without retrying blocked content. A persistent Modeling block still stops the session rather than substituting a decision. No such block was observed in these three accepted runs. Earlier rejected native attempts remain separate and unscored.

## Official economic results

| Task / prospective slot | Scored | Followed | Capital | Net P&L | ROI | Block / timeout |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ZeroShot R2 | 200 | 83 (41.5%) | $174.492344 | +$5.173500 | 2.964886% | 0 / 0 |
| ZeroShot R3 | 200 | 77 (38.5%) | $117.085122 | +$27.530555 | 23.513282% | 0 / 0 |
| Modeling R3 | 500 | 1 (0.2%) | $2.003940 | −$0.969140 | −48.361730% | 0 / 0 |

All 900 cases were answered. Independent exact V1/V2 economic replays agree with each official native evaluator receipt. ZeroShot's same-roster all-follow reference is $402.458056 invested, +$29.171245 net, 7.248270% ROI. Modeling's separate 500-case reference is $1,054.716186 invested, +$67.332856 net, 6.383979% ROI.

## Repeat variation within the new policy

The two prospective ZeroShot repeats agree on **148/200 decisions (74%)** by exact matched ordinal: 54 followed by both, 94 skipped by both, 29 R2-follow/R3-skip, 23 R2-skip/R3-follow. There are 52 flips (26%); follow intersection/union = 54/106 (50.9434%), Cohen's κ = 0.458841. Net P&L range is $22.357055; the descriptive population SD of these two observed repeats is $11.178527. These are two-repeat descriptors, not a triplet or an inferential variance estimate.

The one prospective Modeling repeat followed only ordinal 2; 499 skips are genuine submitted model choices, not missing responses, provider failures or forced strategy. There is no same-policy Modeling repeatability estimate from one run. The earlier original-policy Simple R1/R2 and their existing comparison remain unchanged. Different runs, outcome policies and observed peer durations do not establish a causal effect.

### Where did the $22.36 difference come from?

On the same 200 original cases, the two runs' 54 shared follows contributed +$16.443957 to each; 94 shared skips contributed zero (their all-follow counterfactual was +$12.911148). R2's 29 exclusive follows lost $11.270458 on $90.451147 of capital; R3's 23 exclusive follows gained $11.086597 on $33.043925 of capital. The exact matched-dollar bridge is:

**R2 +$5.173500 → +$11.270458 avoided R2-only net losses → +$11.086597 added R3-only net gains → R3 +$27.530555.** Full-roster all-follow remains +$29.171245.

Post-hoc symmetric exclusion of the largest absolute P&L-flip case, two cases, or five cases (the same excluded cases for both repeats) leaves R3−R2 gaps of +$12.425404, +$7.129091 and +$5.013163, respectively. The established task-wide 5/5 all-follow tail trim is a different sensitivity: on its common retained 190 cases, R2 is −$2.183786, R3 +$7.867299, gap +$10.051085; retained all-follow +$8.511613. The ranking survives these descriptive removals, but the magnitude is concentrated in a few cases. None replaces the original complete 200-case score or establishes a causal effect. Full aggregate-only arithmetic and source digest are in the JSON.

## Native execution and actual load

| Run | Actual native UTC start → finish (Dec 28) | HTTP200 / exact Luna terminals | Input / cached / output tokens | Cache token hit | Reference API equivalent* |
| --- | --- | ---: | ---: | ---: | ---: |
| Z R2 | 08:25:18.049 → 10:27:32.676 | 777 / 777 | 5,397,536 / 3,644,314 / 92,428 | 67.5181% | $0.25797934 |
| M R3 | 10:22:16.476 → 10:56:58.807 | 1,013 / 1,013 | 127,433,086 / 127,185,922 / 20,069 | 99.8060% | $1.30661012 |
| Z R3 | 10:31:33.426 → 12:32:47.423 | 762 / 762 | 5,352,247 / 3,773,239 / 89,020 | 70.4982% | $0.24014319 |

*Reference calculation uses the same pinned comparison rates as prior Luna reports (USD/million uncached input $0.10, cached $0.01, output $0.50), not measured subscription billing. All native HTTP requests/terminal responses above are observed. Modeling actual evaluator fit was 11.909444 s, live 2050.807538 s (up to 1800/15000 respectively); no observed compaction or invalidated attempt. ZeroShot native walls were 7334.627017 and 7273.996018 s, with the same 300-second individual cap.

The three runs all reached natural Harbor COMPLETE exit=0. All 401 native Agent containers and all three logical MCP workspaces were distinct. One physical MCP (2 CPUs / 8 GiB) was shared across the observed intervals, Agent limit 1 CPU / 6 GiB, aarch64 Neoverse-N1 four logical CPUs, no swap; no additional Agent lane. Actual same-profile opposite-mode peer overlap, verified with both genuine endpoints, was **316.200223 s** (Z R2 with M R3) and **1525.380423 s** (Z R3 with M R3). Both Z repeats and M R3 independently pass their preregistered peer policy; no stopped peer or invented finish stamp is used.

## Frozen identity and reproducibility

- Execution and actual MCP source: [d1c81d8](https://github.com/realTaki/memebench/tree/d1c81d81c03382a2649911bef0ec589f62c11345). The native package/image and source provenance are recorded in the [machine-readable result](simple-provider-block-v1-results.json). Exact 22 ZeroShot and 26 Modeling frozen identity fields matched, including full-evidence projection, seed 42, server-owned roster, official V1/V2 inputs, instruction, history/temporal policy, runtime/resource condition and opposite-mode profile. All original artifact SHA-256 values are retained in the result.
- Original strict analyzer deliberately rejects these prospective policies. Separate official native score replay and existing resource/peer-verification helpers were used, without changing the original strict manifest or acceptance gate.
- Complete independent prospective cohort receipt SHA-256: b26661d523800066da9ffe4408c6a4ad429c78041953f8553b31d9c3df71da3a. The actual native receipts and private case/session material stay on the controlled research host. No raw identities or transcripts are published.
