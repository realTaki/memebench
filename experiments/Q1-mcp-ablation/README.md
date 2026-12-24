# Q1: Which MCP information changes copy-trading decisions?

Run **Simple + GPT-6 Luna (Medium)** on the same 200 paper cases (seed
42). All five arms use the same prompts, 18 tool schemas, subscription
OAuth and 300-second deadline. The mask acts on validated tool pages before
the model sees them. Under `agent-autonomy-v2`, it applies to the coordinator
and every optional analyst. Published results used their own pinned checkout:
the earlier delegated protocol supplied identity text to the coin analyst and
forwarded scalar citations. Do not pool those results with new attempts.

| Arm | Information withheld |
| --- | --- |
| `full` | No additional mask beyond the standard point-in-time and text policy. |
| `no-name-symbol` | Only the issued name and symbol. Other metadata, including any eligible description, social links and structural flags, remains unchanged. |
| `no-comments` | Reply records, pagination and comment-bot statistics. The control already withholds reply bodies: a reply timestamp does not establish the body at that time. This measures activity and annotations, not sentiment in the text. |
| `no-derived-finance` | Precomputed market, entry-relative and wallet performance/position summaries, OHLCV and charts. Preserve lifecycle facts, addresses, entry facts, raw history and the original timing gate. |
| `no-basic-metadata` | Direct launch/graduation facts, creator/pool identifiers, structural flags and direct launch anchors in early-buy, bundle and overview chart metadata. Keep name and symbol, chart pixels and caller-specified fixed windows. |

Whole-page masks report unavailable evidence, not a measured zero. Identity
fields use nulls; row counts and pagination are unchanged
even for identity-only rows. The intervention is on **supplied evidence**:
addresses, trade history, chart shape and independent detector outputs
can still provide indirect clues. Tool use is the agent's choice.

## Reproduce

Use the [Simple runner's prerequisites and Pi login](../../benchmarks/copy_trading_zeroshot/simple-agent+GPT-6-Luna-Medium/agent/README.md).
Use the [pinned public input](../../tasks/copy_trading_zeroshot/README.md#release-check)
once the exact version is available. V10 retains the same 500-case paper queue but changes some token metadata pages.
Keep each execution on its exact source commit and dataset. Score earlier
runs with their original checkout and data version.
Use a clean, pinned checkout and a new private log directory.

```sh
cd experiments/Q1-mcp-ablation
umask 077
data=/path/to/mounted-data
./full/run.sh "$data" --preview > /dev/null
./full/run.sh "$data" --check
mkdir log
for arm in full no-name-symbol no-comments no-derived-finance no-basic-metadata; do
  "./$arm/run.sh" "$data" > "log/$arm.jsonl" 2> "log/$arm.stderr" || exit 1
done
python score.py "$data" log > results.local.json
```

Preview checks the queue without inference. The offline check verifies
the original ordered cohort, launch bindings, all five identity projections
and a digest of every control metadata page. It must find both fields on
200/200 cases (183/183 mints), including two cases for the same mint whose
control-only issuance strings are escaped. V9 had 198/200 displayable pairs. Run all five arms from offset
zero with this same release, not a mixture of old and repaired results.
Interleave matched slices with `--offset N --stop-offset M` when practical.
For resumption, append only after verifying the existing ordered prefix.
Resolve execution errors at their exact offsets; explicit timeouts count
as skips. Private ledger rows carry the arm, commit and data fingerprints.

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
