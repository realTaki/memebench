# MEMEBench public data release checklist

**Status:** Current runs use [shared MEMEBench V1](https://www.kaggle.com/datasets/takiwang/memebench/versions/1) and [CopyTrading examples V1](https://www.kaggle.com/datasets/takiwang/memebench-copytrading-task/versions/1). The
[V8 release](https://www.kaggle.com/datasets/takiwang/meme-bench?datasetVersionNumber=8)
is archival. For new contributions check the [release contract](../tasks/copy_trading_zeroshot/README.md#release-check)
against both exact numbered inputs in Kaggle. The owner confirmed permission for the original
fields and historical versions before changing the dataset-level visibility.
Both current V1 Kaggle cards now list [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) for MEMEBench's original curation, annotation, task construction and result compilation. Both V1 releases remain private and unchanged. The current shared dataset is now [V2](https://www.kaggle.com/datasets/takiwang/memebench/versions/2), a documentation-only license correction dated 25 December 2026 UTC. The packaged `LICENSE`, `README.md` and `DATA_SOURCES.md` are corrected; all nine non-document files have identical SHA-256 hashes to mounted V1, with 12/12 V2 files verified (see [receipt](kaggle-shared-license-refresh/verification.json)). The separate task dataset remains V1. The original numbered V1 releases remain the pinned inputs for existing experiments and their reproducibility checks. Public chain facts are not claimed exclusively, and user-authored material, third-party valuations, upstream rights and independent software licenses are outside this grant. Cite Taki Wang and the MEMEBench Contributors with the exact version link and indicate modifications. This metadata update does not change the historical V8 release or constitute permission to publish third-party material. The checklist below governs any subsequent public release.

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
