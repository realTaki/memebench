# Replies and the CopyTrading comment label

`replies.parquet` contains one row per archived comment. `is_bot_comment`, when present, is **the model's binary prediction** using the CopyTrading paper's comment-labeling prompt. It is a reproduction feature, not proof of automated authorship or endorsement. False means the labeler returned false; null means unclassified. The cached MEMEBench rendition retains the original system message and 20 examples and adds the included restatement. It uses GPT-6 Luna, reasoning effort `none`, temperature 0, and an explicit cache breakpoint. This reproduces the labeling procedure with a different serving model, not the paper's exact predictions. The sentiment field is part of the model request but is not published as a reply column.

The upstream prompt snapshot (`copytrading_prompt.json`) comes from [lyc0603/meme, pinned commit](https://github.com/lyc0603/meme/blob/56788d3c871eedd156a0a3983254717cbee90222/environ/prompt.py#L8-L121), distributed with its MIT license in `COPYTRADING-LICENSE.txt`. `paper-cache-padding.txt` is the MEMEBench restatement, not a new labeling rule.

## Decisions variant

A Decisions-enriched release adds `is_bot_comment_decision` (Boolean selected
`Bot` versus `Human`) and `bot_probability_decision` (Float64 probability of the
Bot option, distinct from confidence). A refusal is null in both fields.
These are distinct from the Response reproduction and do not replace it.
Once available, `is_bot_comment_response` explicitly identifies the original
Response reproduction on the same rows. Legacy releases can still use
`is_bot_comment` or the sparse fallback. `token_comment_bot` defaults to Response;
pass `label_source="decision"` to count the Decisions labels.

To reproduce Decisions, start from the pinned **unlabeled** reply source and a
private exact-text index prepared with `label_reply_bots.py prepare`. The online
runner uses GPT-6 Luna on `/v1/decisions`, one Bot/Human choice per comment, up to
400 comments per request and an explicit breakpoint after the shared prompt.
Only text and per-request question indices are sent. The frozen prompt retains
the paper's examples, original phrasing, restatement, and a choice-answer
instruction. Its exact byte fingerprint is recorded in the private checkpoint.
The index and Decisions state must live outside released data.

```sh
# SOURCE, INDEX and DEC_STATE are paths; INDEX is the SQLite text index.
python label_reply_bots_decisions.py check --source "$SOURCE" --text-index "$INDEX" --state-directory "$DEC_STATE"
# Actual API requests require your project key in OPENAI_API_KEY and a budget:
python label_reply_bots_decisions.py run --source "$SOURCE" --text-index "$INDEX" --state-directory "$DEC_STATE" --budget-usd 15
# Build a fresh local artifact, never overwrite the input.
python materialize_reply_bot_variants.py --source "$SOURCE" --text-index "$INDEX" --decisions-state "$DEC_STATE/choice.sqlite" --output "$OUTPUT"
# Add --responses-parquet "$RESPONSE_OUTPUT" to also include a fully verified Responses label.
```

The runner records costs and limits, checkpoints each pack, and halts rather
than duplicating requests with an uncertain outcome. Explicit provider refusals
remain null; a missing or malformed result must be reconciled before release.
Use your own authorization and budget for the external calls.

## Reproduce or change the labels

The script is self-contained with its bundled prompt assets and PyArrow. Keep the private SQLite checkpoint and Batch files in a writable directory outside the released data. From a directory containing these assets:

```sh
run=/path/to/private-writable-run-directory
mkdir -p "$run"
label() { python label_reply_bots.py --state "$run/state.sqlite" "$@"; }
label prepare --model gpt-6-luna --reasoning none --paper-cache-padding paper-cache-padding.txt
label export "$run/batch-01" --limit 100
# Upload the exported part-*.jsonl files as Batch inputs using your own OpenAI project.
# Set endpoint /v1/responses and completion_window 24h. Download each terminal output/error JSONL.
label import "$run/provider-output.jsonl" # supply all downloaded outputs and errors
label status
label export "$run/batch-02" --limit 10000 # after the previous wave settles; size to your queue
label materialize "$run/replies-labeled.parquet" # after all unique texts are labeled
```

The offline script never uploads or uses a credential. Use the [OpenAI Batch guide](https://developers.openai.com/api/docs/guides/batch) for submission and result retrieval. Each request contains just the comment text and frozen prompt; reply, account, and coin IDs are not sent. Exact matching texts share one inference and expand back to all original rows. The original Parquet is never overwritten; a shipped Parquet that already has `is_bot_comment` can be used as input, and the new output replaces only that label column. Each output retains prompt/model provenance in Parquet metadata. Results can vary even at temperature zero.

To modify the method, copy the JSON prompt contract and pass `prepare --prompt-contract your-copy.json` with a **new** checkpoint. Keep the two output fields and types unless you also change the importer. Use a customized version or omit `--paper-cache-padding` according to the experiment, and describe that result as a separate variant. Pick a different `--source` explicitly when reproducing on a different reply table.

For a large run, pass `--available-queue-tokens` and `--estimated-input-tokens-per-request` to `export`. The planned wave leaves 10% of that queue headroom unused by default; actual provider limits apply. Import terminal outputs then call `release-wave PATH --all-terminal-or-unsubmitted` before the next guarded export. Imported successes are skipped.

MEMEBench's tool counts flagged reply rows for the requested coin strictly before the cutoff, and marks the coin true at three or more. This is a separate benchmark rule; the paper used at least two. A partly labeled result exposes the unknown count and can have an unresolved coin flag.
