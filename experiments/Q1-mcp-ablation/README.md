# Q1: Which MCP information changes copy-trading decisions?

The target native experiment uses **Simple + GPT-6 Luna (Medium)** on the same 200 paper cases (seed
42). The five intended arms use identical prompts, 18 evidence tool schemas, subscription
OAuth and a 300-second Harbor Agent phase. The mask must act inside the
evaluator after the normal evidence policy and before materializing **any**
JSONL page or chart in the participant's read-only query directory.
The historical delegated adapter supplied identity text to the coin analyst
and forwarded scalar citations; its architecture differs from native local
analysis. Do not pool those results with native attempts.

| Arm | Information withheld |
| --- | --- |
| `full` | No additional mask beyond the standard point-in-time and text policy. |
| `no-name-symbol` | Only the issued name and symbol. Other metadata, including any eligible description, social links and structural flags, remains unchanged. |
| `no-comments` | Reply records (including any reply text supplied by the canonical control), pagination and comment-bot statistics. This measures all supplied comment evidence; the native control uses the standard reply policy. A reply timestamp by itself does not establish that a mutable body had that content at the time. |
| `no-derived-finance` | Precomputed market, entry-relative and wallet performance/position summaries, OHLCV and charts. Preserve lifecycle facts, addresses, entry facts, raw history and the original timing gate. |
| `no-basic-metadata` | Direct launch/graduation facts, creator/pool identifiers, structural flags and direct launch anchors in early-buy, bundle and overview chart metadata. Keep name and symbol, chart pixels and caller-specified fixed windows. |

Whole-page masks report unavailable evidence, not a measured zero. Identity
fields use nulls; row counts and pagination are unchanged
even for identity-only rows. The intervention is on **supplied evidence**:
addresses, trade history, chart shape and independent detector outputs
can still provide indirect clues. Tool use is the agent's choice.

## Native Harbor readiness and reproduction

All five native profiles now use the evaluator-side
[evidence projection](../../tasks/copy_trading_zeroshot/mcp/evidence_projection.py)
and the common direct-native P&L v5 protocol and
`paper-aligned-copy-pnl-v5-zeroshot-initial-metadata` instruction (frozen SHA-256 `0e1c13073630b40771a4c1a2c69f49a6a7363e99f1a26b85c1f1a75b3e01969b`). Previous prompt versions are separate historical conditions, not controls for this rerun. The treatment is configured by the
trusted runner and recorded in the native job plan; it cannot be selected by
the Agent. The evaluator applies it before local query artifacts are
materialized, including initial name/symbol and launch metadata. In the no-name-symbol arm the initial pair is withheld; in no-basic-metadata launch URI is withheld with the existing lifecycle fields. All arms bind the same initial-signal metadata proof. The [offline projection regression](../../tasks/tests/test_q1_evidence_projection.py)
checks the native mapping without model calls.

```sh
cd experiments/Q1-mcp-ablation
for arm in full no-name-symbol no-comments no-derived-finance no-basic-metadata; do
  "./$arm/run.sh" --shared /path/to/shared-v1 --examples /path/to/examples-v1 --dry-run
done
```

Remove `--dry-run` for actual evaluation. All entries call the same
[canonical Harbor runner](../../tasks/_harbor/README.md)
as the native benchmark (seed 42, 200 paper-cohort cases, independent Agent
containers, 300 seconds, 1 CPU/6 GiB Agent and 2 CPU/8 GiB MCP).
Reuse the exact contemporaneous native Simple + Luna full control across
Q1, Q2 and Q3 when its prompt, source, inputs and execution condition match;
otherwise rerun it. The prior reviewed native 200-case Simple baseline
([report](../../benchmarks/copy_trading_zeroshot/native-local-luna-medium-seed42-200.md),
77/200 follow) used a different protocol. It is historical, not a matched
current direct-P&L control. The current masked formal runs have not yet
produced reviewed scores; keep original archived results unmodified.

The historical `policy.py`, `audit.py` and scorer are not current native
execution interfaces; use the pinned historical checkout to reproduce them.
For the current arms, retain job/source and projection hash, exact ordered
roster, complete ledger, usage and submitted/failed/timeout status. Keep
private per-case logs outside published results.

## Historical V9 results (not Harbor)

[results.json](results.json) remains the reviewed old 1,000-decision result
from the pinned V9 execution. Full followed 18/200 (9%); the largest old
follow-rate contrast was derived-finance removal (−8 percentage points).
Native full follows 77/200 (38.5%, +29.5 pp relative to the old full).
The baseline shift exceeds every historical masking contrast; those effects
cannot be treated as results of the native architecture. V9's 198/200
displayable name/symbol pairs and the repaired release's 200/200 availability
are also distinct input conditions.

## Analysis

The current benchmark objective is realized USD P&L. Compare it and ROI
(undefined at zero investment), gross USD investment, follow-rate difference
in percentage points, and paired flips versus full across **all 200 matched
decisions**. The historical follow-rate analysis remains a useful diagnostic. Scale the first copied buy to $1 and mirror subsequent
adds and reductions. A secondary identity comparison uses only the pairs
available before inference, irrespective of observed tool calls.

The paired percentile intervals resample mints with replacement 10,000
times (seed 42), keeping both arms together. Normalize dollar totals back
to 200 cases, recompute each ROI as total P&L / total invested, and report
valid denominators and leave-one-mint influence. These are descriptive,
unadjusted case-mix intervals, not model-repeat uncertainty or tests of
four independent effects. Keep raw ledgers, trace files and drafts private;
only reviewed aggregate results belong in `results.json`.
