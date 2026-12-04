# Original CopyTrading rows: offline provenance gate

**Current status: blocked on an authoritative input.** The pinned author repository publishes code for the filtering and label definition but not the `trader_features_merged.csv` read by its preprocessing script. The exact file was not found in the inspected Oracle MEMEBench build artifacts. This is not proof that the author did not share the data elsewhere.

## Do not substitute the MEMEBench coin cohort

The current MEMEBench `is_paper_sample` field only tags a task row when its token belongs to the MEMEBench paper-mint cohort. Its evaluator labels come from MEMEBench's own eligibility and closed-position cash-flow reconstruction. It is not a roster of original-paper wallet × token rows and its labels must not substitute for the authors' outcome. The original adapter describes how the three roles are presented, not verified identity of the underlying rows. The 2,042,878 token-cohort rows and the 1,324,370 after the default history filter are **not** published-paper sample counts.

## Author evidence

- [Paper v3 §5.1.1](https://arxiv.org/html/2601.08641v3#S5.SS1.SSS1): the unit is wallet × coin at the first transaction, time-ordered 70/15/15, ground truth is realized-profit sign. [§5.1.2](https://arxiv.org/html/2601.08641v3#S5.SS1.SSS2) uses a return window covering previous projects 11–15.
- [Pinned `ml_features.py`](https://github.com/lyc0603/copytrading/blob/b1cb1bc39974f07fce0f44c343975715215508d3/scripts/ml_features.py#L25-L115) selects strictly earlier project records and skips history length `<= 15`, even though the constant's comment says “at least”. Exactly 15 is excluded; 16 is eligible if other checks pass. The code counts records in its own `trader_project_profits` input, not MEMEBench's distinct eligible-token counter.
- [Pinned `trader_analyzer.py`](https://github.com/lyc0603/copytrading/blob/b1cb1bc39974f07fce0f44c343975715215508d3/environ/trader_analyzer.py#L39-L79) calculates signed USD cash flow divided by buy cost for eligible projects (positive cost, nonnegative ending token balance, mint suffix `pump`). That is not MEMEBench's closed-quantity filter. The full source query universe, cutoff and extraction versions still matter.
- [Pinned `ml_preprocess.py`](https://github.com/lyc0603/copytrading/blob/b1cb1bc39974f07fce0f44c343975715215508d3/scripts/ml_preprocess.py#L7-L26) drops incomplete records, uses `label > 0` (break-even is false), splits by the 0.70 and 0.85 date quantiles, and keeps each cutoff timestamp on the earlier side.

## Row-level schema for the curated task release

Use a nullable categorical `paper_split`, separate from evaluator outcomes:
`train`, `validation`, or `test` means positively matched to a verified original row and frozen split;
`non_paper` means confirmed outside a complete authoritative roster;
null means not yet verified, including an unavailable or incomplete roster or an ambiguous mapping.
An unmatched row against a partial roster is **not** `non_paper`. Do not overload the previous
Boolean `is_paper_sample` while it still means token membership. The author-artifact preprocessor
only writes positive membership rows; the other states are assigned at verification/join time.

## Precompute before any model run

1. Acquire the original data file with recorded provenance and its SHA-256, or rebuild with the pinned author code and save the exact historical queries, input versions, assumptions and checksums. Label the latter as a code-based reconstruction, not as exact author-artifact identity.
2. Run `python -m scripts.freeze_author_paper_rows AUTHOR_CSV OUTPUT --sha256 HASH --source-reference REFERENCE --source-kind author-artifact` in a trusted private workspace with Pandas and PyArrow. For a documented rebuild use `pinned-author-code-rebuild`. The script freezes eligible row keys and splits in `membership.parquet`, outcome labels separately in `evaluator_labels.parquet`, and hashes plus cutoffs in `receipt.json`. Nothing is sent to a model.
3. Map each frozen author row to a unique MEMEBench wallet, token, and comparable decision transaction/time. Keep split time `date` separate from feature timestamp `first_txn_date`; reject conflicting, ambiguous or unmatched rows instead of finding a “nearest” replacement. Record exact match/mismatch counts and label agreement; never substitute the MEMEBench outcome for an unmatched author label.
4. Freeze reviewed role input fixtures and hashes after the mapping; use only those cases for a reported paper-aligned run. Keep evaluator labels and unrestricted history away from the model, and report whether inputs include necessary Coin comment/chart evidence. A mock or MEMEBench-token-cohort smoke test is not an original-paper evaluation.
