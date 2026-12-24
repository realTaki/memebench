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

Only the unmasked `full` baseline is currently runnable with native Harbor.
For this baseline the actual reviewed native 200-case Simple result exists
([native report](../../benchmarks/copy_trading_zeroshot/native-local-luna-medium-seed42-200.md):
77/200 follow, 38.5%). The four masked entry points explicitly stop before
starting any trial because the native evaluator has no evidence projection hook.
They never run as unmasked controls or fall back to the old host adapter.

```sh
cd experiments/Q1-mcp-ablation
./full/run.sh --shared /path/to/shared-v1 --examples /path/to/examples-v1 --dry-run
# For a separately authorized new baseline:
# ./full/run.sh --shared /path/to/shared-v1 --examples /path/to/examples-v1
```

The launcher calls the same [canonical Harbor runner](../../tasks/_harbor/README.md)
as the native benchmark (seed 42, size 200, paper cohort, independent case
containers, 300 seconds, 1 CPU/6 GiB Agent and 2 CPU/8 GiB MCP).
No private decision logs or model calls are produced by --dry-run. The
historical `policy.py` contains the reviewed projection logic; the old
The old standalone adapters remain in the pinned Git history. Historical `audit.py` and scorer are not native execution
interfaces. Use the original pinned checkout if reproducing a historical run.

### Minimal native mask integration

- Register exactly the five existing arms as an evaluator-owned immutable
  ZeroShot experiment setting. A canonical benchmark (no experiment setting)
  and Q1 full must remain byte-equivalent for evidence and prompts.
- Apply the pure policy from [policy.py](policy.py) to the validated tool page
  in `tasks/copy_trading_zeroshot/mcp/server.py` before `query_artifacts.materialize`
  or inline serialization, consistently for coin/wallet/timing. Withheld whole
  pages must return unavailable evidence and write **no** unmasked artifact;
  preserve registered schemas and pagination where the mask permits rows.
  The trusted setting travels from the canonical Harbor job plan through the
  evaluator-only sidecar mount/config, not a model-selectable option.
- Bind arm and mask source digest to the job plan, private native receipt and
  reviewed aggregate; prevent resume or provider recovery across different
  treatments. Run invented-fixture offline checks for all five arms, including
  no bypass via local query files, chart images, other roles or parallel calls;
  then verify the shared real 200-case roster and identity metadata.
- Reproduce all four treatment arms against a contemporaneous, identically
  qualified native full control. The existing 200-case baseline is a useful
  reference; count it as the matched control only if the integrated full path,
  exact snapshot and treatment-independent conditions are verified. Otherwise
  rerun full too. Do not publish a native Q1 score until complete matching
  receipts exist. No model ablation was started by this migration.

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

The primary endpoint is the difference in follow rate versus full, in
percentage points, across **all 200 matched decisions**. Also report
gross USD invested, realized P&L and ROI (undefined at zero investment),
plus paired flips. Scale the first copied buy to $1 and mirror subsequent
adds and reductions. A secondary identity comparison uses only the pairs
available before inference, irrespective of observed tool calls.

The paired percentile intervals resample mints with replacement 10,000
times (seed 42), keeping both arms together. Normalize dollar totals back
to 200 cases, recompute each ROI as total P&L / total invested, and report
valid denominators and leave-one-mint influence. These are descriptive,
unadjusted case-mix intervals, not model-repeat uncertainty or tests of
four independent effects. Keep raw ledgers, trace files and drafts private;
only reviewed aggregate results belong in `results.json`.
