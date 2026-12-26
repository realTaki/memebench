# Modeling: Simple × GPT-6.1 Terra Medium · 500 cases

**Result (reviewed evaluator-complete):** 500/500 explicit accepted decisions, 361 follows (72.2%), 139 skips. Realized P&L **+$105.91** on $808.36 gross capital (13.10% ROI). Every decision was answered and independently verified. The original Harbor trial remains marked **STOP**, as its host failed to parse the final completion output after the native child ended successfully. The original exact verifier passed offline against the sealed evaluator evidence; no model was called and no missing answer was substituted.

| Metric | Current Terra Simple | Same-roster all-follow |
|---|---:|---:|
| Scored cases | 500 | 500 |
| Followed | 361 (72.2%) | 500 (100%) |
| Gross capital | $808.356791 | $1,054.716186 |
| Realized P&L | +$105.906559 | +$67.332856 |
| ROI | 13.1015% | 6.3840% |

Independent official task V2 replay matches the evaluator, reviewed verifier reward, and all 500 genuine decisions. Skipping avoided 88 losing signals ($65.399719), missed 49 winning signals ($26.826016), and omitted two flat outcomes. Relative to the [same-roster all-follow reference](all-follow-paper-seed42-500-v2.md), P&L was **+$38.573703** on $246.359395 less capital. This is one historical cohort, not evidence of future performance.

## Native execution, timing and cost

One persistent Simple Agent, direct subscription OAuth; returned native `gpt-6.1-terra` Medium. Full evidence, shared dataset V1 / task V2, seed 42 chronological 500, fit cap 1,800 s and shared live cap 15,000 s. Progressive point-in-time history and keyset pagination; all 500 accepted time/block boundaries and resource limits verified. Agent 1 CPU/6 GiB, shared MCP 2 CPU/8 GiB.

| Measurement | Actual |
|---|---:|
| Fit voluntarily sealed | 13.662846 s |
| Live phase | 11,756.351164 s |
| Mean live time/task | 23.512702 s |
| Fit + live | 11,770.014010 s |
| Fit + live/task | 23.540028 s |
| Native HTTP 200 / returned Terra terminals | 2,036 / 2,033 |
| Reported input / cached input / output | 420,407,875 / 419,703,678 / 73,271 |
| Input-weighted cache hit | 99.832497% |
| Max individually metered input | 482,410 |
| Measured-input long-context responses | 636 |
| Reference API-equivalent estimated total | $34.3320065 |
| Estimated measured cost/task | 6.866401¢ |

The fit and live time include actual provider-recovery waiting and the native compaction, not post-run verification. Three HTTP 200 streams had no terminal response; each unclassified gap was recovered in the same native session at ordinal 9, 26 or 267 (1,170.389 s total observed recovery wall time). Their token usage is unavailable. There was no observed 429 or incomplete returned response. All 500 explicit submissions completed 3,243.649 s before the live deadline. Pinned reference Terra rates (USD/million uncached $1, cached $0.05, output $5) yield $22.0557359 at short rates plus $12.2762706 observed long-context surcharge above 272,000 input tokens (2× input, 1.5× output). The estimate includes only reported terminal input/output, including native compaction, with unknown gap usage excluded. It is not an actual subscription bill.

## Observed session behavior

The actual 4,089-event session log contains 1,999 matched tool calls/results: one history query during fit, 495 in live, 500 current-signal claims, 499 local shell calls, and 500 submissions. All 500 submitted ordinal/boolean pairs match the trusted evaluator ledger. Longest identical decision streak was 19 consecutive follows. An MCP bridge interruption before ordinal 178 recovered within the same session; one native compaction completed before ordinal 345 (24.529 s, 477,114 input / 624 output summary tokens, resumed input 8,872). The historical stopping positions near ordinals 332 and 403 were passed, without establishing the cause of old failures or claiming that future faults cannot occur. No causal claim is made about recovery, tool use, strategy, or P&L.

## Final receipt reconciliation

The actual native trace ended with `harness_end: complete` at 22:25:14 UTC, with 500 legal accepted decisions and native child exit code 0. A recovered bridge diagnostic appeared in the merged completion output; the original host parser rejected the final structured receipt. Thus the original Harbor record remains STOP with its original exception and trial hash. Native final inference JSON, the original native verifier receipt, and a formal batch-result SHA are unavailable. The subsequent review was not a rerun: the original rendered verifier script, extracted from the pinned task, executed offline with network disabled in the exact MCP image. It exited 0 and emitted reward `scored_cases: 500`, `realized_pnl_usd: 105.9065587798323`. The analyzer's [reviewed-completion validator at 232748a](https://github.com/realTaki/memebench/blob/232748a395518fdd2b766c80b05817a1cb6e843b/experiments/native_score.py) accepts only this hash-bound reconciliation and retains the unavailable original batch hash as null. A separate independent check verified all 25 review artifact hashes, the full selected Parquet replay, and original session submission order. This is a **reviewed evaluator-complete** result, not an original native Harbor COMPLETE.

## Reproduction

- Job `copy_trading_modeling-98d915f47a06`; [actual pinned source 0452f99](https://github.com/realTaki/memebench/tree/0452f99159b41cfa89d35914f90ac24047c880dc); shared MCP source `6b7cb547514a2ead5521666b68c0c3862dfefef0`.
- Plan SHA-256 `65e626eab5a596f197f7575fb28957bdfbd78587de9300cca58c163cfe3a3305`; evaluator `d7db55db8beebc28ed3d0684169e10f4a5b9609b9fcd2aa5827513353d0d2074`; ledger `757fbb7a2ba69d7f1acd95505d32ef15e2af99e65e06e4d700ccb0cba5669396`; accepted times `101cc82b40486001ccbe1cbe69602a205fef98d2da80212c335b6b8592579682`; roster `c68bcb5718a54bb4fa7b91c81426eb6e21d1d30cef59630e98df86bca84ed2f6`; admission `c970e650e8bddc3029a494741184c2331e4ad19103a5cd39cc7e681ec74c43ab`; resources `69dd40319244dbaaaef2c6c870f6a9d50e77044d5eb2b694a7ae864dfa1c5c9a`.
- Original STOP trial SHA `29c8f34ba9cee34ac090cb281378595c0770b974ae9a40cc5648c8007d78ee09`; reviewed completion `85d15fe316df8a1e4449d67a3a2ff91faec382bd7e74d40fc73bdb2996e5b424`; exact offline verifier reward `a3685dc7119d9da579e44e3aa4214f5da9eb381cbe1ee0b6802ddc9bd11a7e44`; original verifier script `947f12074fb096f71b70cae9b54de0a6e760c5bab8e368c5503ed6c7dba36bc8`.
- [Machine-readable aggregate](native-direct-pnl-v6-dynamic-terra-simple-seed42-500.json); [matching old 200-case report](native-direct-pnl-v6-dynamic-terra-simple-seed42-200.md) remains archived. Previous stopped attempts are not pooled. No raw private session text, case rows, or credentials released.
