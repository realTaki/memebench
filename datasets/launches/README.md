# Original launch-identity supplement

`launch_identity_supplement.json` is a separate versioned, evaluator-side input. It does not replace the original V1 `tokens.parquet` or `launches.parquet` or change Kaggle data. It contains 519 unique verified successful original Pump Create identities (402 previously verified + 117 recovered for the fixed Modeling roster), including the original URI parameter for all 519. The 402 existing raw names and symbols match V1 exactly. Two same-slot cases carry proof of the Create preceding the trigger in the finalized block's transaction sequence; neither this nor the earlier-block timestamp-tie allowance changes trading-history cutoffs. The URI is the creation-time string only; linked content is not fetched or treated as historical evidence.

SHA-256: `4970d914091f5c98440f15f846e1f11414a90fcf9ef2821798d373e3a161f891`. The artifact records its immutable source data, official [Pump IDL](https://github.com/pump-fun/pump-public-docs/blob/e244b35ba70864c029411e81ed1bbd4dee4d2926/idl/pump.json), collector, source-proof digests and per-record receipt commitments. Decoding is against the original finalized `getTransaction` Create instruction, not a later catalog or metadata snapshot. Raw UTF-8 strings are JSON-escaped for lossless storage. Private selective RPC receipts, roster identities, and labels are not committed.

For reproducibility, run the three preparation-only scripts from the repository root with PyArrow available; substitute actual private proof paths and the approved collection bound:

```sh
python datasets/launches/prepare_launch_identity_queue.py \
  --roster "$ROSTER" --prior-proof-sha256 "$PRIOR_PROOF_SHA256" \
  --output "$QUEUE" --max-unique 117
python datasets/launches/fetch_launch_identity_supplement.py \
  --queue "$QUEUE" --receipt-dir "$RECEIPTS" --output "$RECOVERED" \
  --max-unique 117 --offline
python datasets/launches/merge_launch_identity_supplement.py \
  --prior-evidence "$PRIOR_EVIDENCE" --new-collection "$RECOVERED" \
  --new-receipts "$RECEIPTS" --output "$CANDIDATE"
sha256sum "$CANDIDATE"
```

`--offline` re-verifies already saved receipts without RPC. Omit it only when explicitly preparing a new bounded collection with the public read-only Solana RPC. For a different seed/roster, use `--existing-supplement` to identify remaining proof needs before scheduling an agreed collection. The committed supplement is not blanket coverage for all mints: use only identities supported by the matching historical proof, leave unsupported metadata unknown, and pin the exact same artifact digest across any compared arms. The collection runs before evaluation, never inside the participant container.
