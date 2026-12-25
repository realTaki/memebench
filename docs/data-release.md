# MEMEBench public data release checklist

**Status:** Historical V1 conditions use [shared MEMEBench V1](https://www.kaggle.com/datasets/takiwang/memebench/versions/1) and [CopyTrading examples V1](https://www.kaggle.com/datasets/takiwang/memebench-copytrading-task/versions/1). The
[V8 release](https://www.kaggle.com/datasets/takiwang/meme-bench?datasetVersionNumber=8)
is archival. For new contributions check the [release contract](../tasks/copy_trading_zeroshot/README.md#release-check)
against both exact numbered inputs in Kaggle. The owner confirmed permission for the original
fields and historical versions before changing the dataset-level visibility.
Both current V1 Kaggle cards now list [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) for MEMEBench's original curation, annotation, task construction and result compilation. Both V1 releases remain private and unchanged. The current shared dataset is now [V2](https://www.kaggle.com/datasets/takiwang/memebench/versions/2), a documentation-only license correction dated 25 December 2026 UTC. The packaged `LICENSE`, `README.md` and `DATA_SOURCES.md` are corrected; all nine non-document files have identical SHA-256 hashes to mounted V1, with 12/12 V2 files verified (see [receipt](kaggle-shared-license-refresh/verification.json)). The separate task dataset remains V1. The original numbered V1 releases remain the pinned inputs for existing experiments and their reproducibility checks. Public chain facts are not claimed exclusively, and user-authored material, third-party valuations, upstream rights and independent software licenses are outside this grant. Cite Taki Wang and the MEMEBench Contributors with the exact version link and indicate modifications. This metadata update does not change the historical V8 release or constitute permission to publish third-party material. The checklist below governs any subsequent public release.

## CopyTrading examples metadata upgrade (local candidate)

The task-examples upgrade adds original, point-in-time launch metadata directly to
the task table, not a roster-dependent sidecar. The base V1 table has
15,506,158 examples in 519 row groups (2,917,203,420 bytes), with stable sample
IDs, signal coordinates, eligibility, and evaluator-only economics. The new
table must preserve these rows, ordering, types and values exactly, adding
only the new metadata field(s). This is a new numbered task-data condition,
not a claim that older benchmark scores were obtained from it. The shared
data V1/V2 artifacts and task V1 remain unchanged.

A projected full-V1 scan found 33,676 distinct eligible mints, all uniquely
matched to the local launch table; the paper subset is 1,324,370 examples
across 7,831 mints. Launch timestamps, blocks, transaction IDs, creator and
pool can be supplied only when the launch precedes the issued buy. Original
Create name, symbol and URI require the matching attested mint, transaction,
and slot. Never fill missing original fields from a later mutable snapshot or
fetch the URI's current content. Same-slot identity requires finalized
transaction order or is left unknown. The prior 519 verified Create identities
covered 571,189 examples; 11,373 distinct same-slot trigger pairs across the
full V1 population (2,287 paper) remained unproved before new collection.
The candidate's measured coverage is 676 unique verified Create identities,
15,494,770 examples with safe launch facts (1,322,074 paper examples), and
683,710 examples with verified original name and symbol (all in the paper
subset, 51.62% of paper examples). All other unsupported initial fields remain
null. Independent readback confirms the seed-42/N500 ordered roster SHA
`838d3bfd6e380f1379152c2a9aa3c8d6a2a74a581809311f6f5fc67f5a5876a5`,
500/500 original names, symbols, URIs, launch transactions and receipt
commitments, and exact equality of all selected original scoring fields.
The canonical all-follow replay remains $1,054.7161855 invested,
+$67.3328559 net P&L, 6.3839786% ROI. The separate seed-73/N17 no-model
reader check preserves the V1 roster and score and reports eight attested
name/symbol pairs, leaving the rest honestly unknown. Unknown means null,
not a negative label. The generic MCP uses the same per-example metadata
column(s) for any supported seed or cohort size and must not expose the
evaluator-only labels.

For broader original Create coverage, the documented
[Flipside decoded instruction view](https://flipside-3887e776.mintlify.app/blockchain-data/solana/core/ez-events-decoded)
or [Dune Solana raw instruction table](https://dune.com/docs/data-catalog/solana/instruction-calls)
can provide a bounded, exact transaction-signature join instead of tens of
thousands of separate RPC calls; the latter includes raw instruction bytes and
transaction ordering coordinates. Any such new export must first establish
allowable access, cost and redistribution, then decode original Pump Create
instructions and verify matching mint, slot and successful transaction. No
new account, paid query or unbounded collection is part of this release.

The independently verified local candidate is 3,024,516,894 bytes, with
SHA-256 `4f367588460616b7f276da68ecbbdaa1fe8e46c8b282a2bd050093b1d97d7699`
and Parquet footer SHA-256
`dc7c59ebfd42f081022abb6137e428344c7740b4e3adc48d0e678f77d7d270ef`.
The original V1 file SHA-256 is
`7a8e02596c09e2989d666a118278f108ce6057524d03fd4ae38c126fa217ef2e`.
The builder verified every original Arrow value and all 519 row groups
against V1. The only added column is `initial_token_metadata`, a struct of
launch timestamp/block/transaction, creator and pool, original name/symbol/URI,
identity receipt digest and optional same-block ordering evidence. Builder and
attestation provenance is embedded in the Parquet schema metadata under
`initial_metadata_provenance`. No separately mounted proof file is necessary
for evaluation.

The intended upload is a new version of the existing private Kaggle task
dataset, keeping all earlier versions and CC BY 4.0's original-curation scope
intact. Verify the full bytes of the locally prepared file, original-field
row equality, exact new schema, measured metadata coverage and scorer replay
before upload. After the authenticated owner publishes, read back the exact
numbered Kaggle release and independently verify its bytes/schema/checksum
against the local candidate before labeling remote reproduction as available.
A local candidate without that readback is not an online release. At this
check the saved Kaggle owner CLI denied both metadata and notebook access and
reported authentication required; the cloud browser was not signed in.
No remote version change has been performed and the current numbered task
version remains unverified remotely. Treat `examples-v2` as the **local**
candidate identifier until the owner-authenticated version is created and
read back; do not advertise a numbered remote V2 URL prematurely.

After the existing owner login is restored, read the task dataset's exact
current version, file inventory and metadata. Stage the validated Parquet
(without modifying its bytes) and unchanged existing ancillary files with
the original metadata. Use `kaggle datasets version --path ... --message ... --keep-tabular`
without deleting old versions or changing visibility/licensing. Wait for
the exact returned version to become READY; verify its numbered
`owner/dataset/version` file inventory and read back `examples.parquet`
from that version to compute the full SHA-256. An owner-authorized no-GPU
Kaggle notebook may independently hash the exact versioned mount instead
of downloading another multi-GB copy. Only a matching digest qualifies the
remote release.

## Provenance and release decisions

The current canonical tables descend from the merged v2/08c and Dot exports, as described by the existing Kaggle dataset card. The pinned [upstream collection code](https://github.com/lyc0603/meme/blob/3c899a1fdc991d92986b6fb8cfd6039e4d2ca810/environ/snowflake_fetcher.py) identifies relevant upstream systems. It is evidence of a collection route, not proof that every row came from that route or that the provider granted redistribution rights. Attach the exact export query, input snapshot or table, collection date, and governing terms or permission for each path before clearing it.

| Path in canonical data | Verified lineage and content | Public-release treatment |
| --- | --- | --- |
| `trading/trading.parquet` | Merged on-chain Solana swap exports, locally projected to 13 fields. The upstream collector identifies Flipside via Snowflake; this export also contains normalized venue/IDs and USD valuation, not just raw chain facts. | Confirm the actual upstream tables and terms for the exports, including pricing/valuation. If the provider export is not cleared, rebuild independently from a source explicitly permitting redistribution and document what differs. Do not relicense provider-derived columns by default. |
| `trading/coin.index`, `trading/trader.index` | Locally built indexes: address keys, offsets and row positions referring to one exact Parquet file. | Follow the trading table clearance. Regenerate and verify both if the public table changes; never publish indexes pointing to the private file. |
| `transfers/transfers.parquet` | Normalized on-chain transfers merged and deduplicated with a derived `transfer_id`. | Confirm exact transfer tables and data-share terms, or rebuild directly from a redistributable source. Review linkability of wallet addresses. |
| `launches/launches.parquet` | Launch/graduation records from the merged sources, with paper-cohort membership layered on top. | Confirm source/event rights and review the cohort provenance. The curated projection drops `is_paper_sample` here: all 33,778 rows match non-empty `paper_sample_cohorts`. Preserve the separate task-table flag. |
| `tokens/tokens.parquet` | The existing data card records mixed Metaplex/on-chain, Pump.fun API, and off-chain JSON metadata. | Treat source-specific names, descriptions, URIs and social links separately. Prefer a minimum factual projection from cleared sources; exclude unverified text and links from the public artifact. |
| `replies/replies.parquet` | Upstream collector uses the Pump.fun frontend replies endpoint. The source carries author addresses, usernames and some profile/media fields, and two locally generated Bot label variants. The curated private table drops profile images while retaining usernames. | Keep raw text, profile information, media links and per-author identifiers out of the public package unless specifically cleared. Removing usernames/avatars alone is not clearance. Assess any aggregate-only alternative separately for the original acquisition terms, re-identification and provider terms; mark Bot outputs as model-generated predictions, not verified identities. |
| `tasks/copy_trading/examples.parquet` | Project-built first-buy tasks and evaluator outcomes derived from canonical trades and the documented paper cohort. | Check input dependencies and wallet linkability before clearing task rows. Keep outcomes inaccessible to the responding agent during blind evaluation. Include a note if a public sample or projection changes the evaluation population. |
| `replies/repro_decisions.py`, `replies/repro_responses.py` | Reproduction code, separate from the reply corpus; paper prompt/examples have upstream code provenance. | Package both files alongside the replies table on Kaggle only; do not track them in Git. Review code and incorporated notices separately from data, remove no required attribution, and ensure no private files, credentials, or raw input are bundled. |

### Evidence still needed

- **Chain data:** match both legacy exports to their exact Flipside/Snowflake tables and pricing inputs. [Flipside's data-share description](https://flipside-3887e776.mintlify.app/snowflake-data-shares/overview) documents access, not a grant to publish these exports. Record the terms applicable to the original access or written redistribution permission, or choose an independently redistributable source. Keep an explicit evidence entry for each source.
- **Replies and metadata:** distinguish the historical frontend replies endpoint from the current keyed Developer API. [Pump's current Terms of Use §18.1](https://pump.fun/docs/terms-and-conditions) describes ownership of user materials. [Developer API Terms §8.3(a)](https://docs.pump.fun/terms/) restrict making API data available as a dataset. Do not assume the newer API terms alone resolve the historical collection route or that a public page permits bulk republication. Confirm the relevant route, dates and permissions before release.
- **Code vs. data:** the two referenced upstream repositories include MIT code notices. Preserve applicable notices and keep code licensing separate. Those notices do not license the input datasets, platform content, or the current mixed export. Do not publish a blanket `LICENSE` for that export.

## Release gates

1. Record the exact path/column allowlist, provenance, applicable grant and attribution for every published artifact. Build the public variant in a separate directory; keep the original private.
2. Review raw text, media/links, addresses, profiles and linkability. Check historical versions and old download links before changing dataset visibility. If historical payloads cannot be cleared, leave the dataset private and document which artifacts would require separate approval.
3. Rerun schema, row counts, sort keys and index readback; verify task inputs do not expose evaluator labels. Record the manifest, hashes, benchmark-code commit, and any limits on comparability.
4. Use a clear license label only for material with confirmed rights. **CC BY 4.0 covers the project-authored scope specified for the current V1 releases**, not every underlying input. Verify the applicable grant on future artifacts before publication. Preserve applicable third-party notices and clearly exclude material not covered by the grant. If Kaggle's presentation cannot make that distinction clear, separate the artifacts instead. See [Kaggle dataset docs](https://www.kaggle.com/docs/datasets) and [CC BY 4.0 §§2(a)(5)(B), 3(a), and 4](https://creativecommons.org/licenses/by/4.0/legalcode).
5. Confirm owner approval of the public artifacts, title, credit list and metadata before making anything public. Keep all existing private versions unchanged unless separately authorized. After publication, verify the public file list without owner credentials.

## Kaggle data-card draft: How to cite

> For a registered result, cite the canonical MEMEBench dataset release, exact version and code revision, plus the release DOI once it is verified. If you use MEMEBench in published work, please cite the exact version and, once available, the verified companion paper. Cite applicable upstream sources separately. This citation request is separate from the dataset terms.

Use the first template once the dataset version and credit list are confirmed. Until there is a public paper, omit the second citation from the public card. The external work by Luo et al. in [the references](../reference/copytrading-paper.md) is a separate upstream paper, not a substitute for a MEMEBench paper citation.

```bibtex
@misc{memebench_dataset,
  author       = {{MEMEBench Contributors}},
  title        = {{MEMEBench}: Historical Trades and Wallet Activity},
  howpublished = {Kaggle dataset},
  year         = {RELEASE_YEAR},
  note         = {Version VERSION},
  url          = {VERSIONED_DATASET_URL}
}

@misc{memebench_paper,
  author = {CONFIRMED_PAPER_AUTHORS},
  title  = {CONFIRMED_PAPER_TITLE},
  year   = {PAPER_YEAR},
  url    = {PAPER_DOI_OR_PREPRINT_URL}
}
```

Examples: [Stanford SNAP Bitcoin OTC](https://snap.stanford.edu/data/soc-sign-bitcoin-otc.html) asks users to cite its companion papers; [UCI Human Activity Recognition](https://archive.ics.uci.edu/dataset/240/human%2Bactivity%2Brecognition%2Busing%2Bsmartphones) lists its paper, independent dataset DOI and CC BY license separately.

## Provider permission request checklist (not sent)

Name the exact source tables/routes and export dates, the columns and approximate volume, the requested availability on Kaggle, and the intended downstream license. Ask whether redistribution of raw extracts and derived aggregates is permitted, what attribution is required, and whether user-generated content or specific fields must be excluded. Keep the response or contract clause as evidence; silence is not permission.
