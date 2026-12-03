# Copy-trading model input coverage

Source: the three prompt templates and the image part of the pinned upstream
`reference/copytrading/scripts/mas_batch.py`. This matrix covers the 17
sample-specific text inputs and the one candlestick image, not all columns
in the historical transport files. `CopyTradingOriginal` builds these slots
for the exact decision issued by the same canonical `Evaluation`.

| Role | Upstream model input | Point-in-time tool and output |
| --- | --- | --- |
| Wallet | `t_stat` | `wallet_rolling_returns.return_t_stat` |
| Wallet | `average_ret` | `wallet_rolling_returns.mean_return` |
| Wallet | `std_ret` | `wallet_rolling_returns.std_return` |
| Wallet | `num_trades` | `wallet_rolling_returns.closed_token_count` counts each eligible mint once, starting at its first closed round. Until then, the position appears only in `open_rounds` when its balance can be resolved. `closed_round_count` counts each completed round. |
| Wallet | `five_to_one_ret` | `wallet_rolling_returns.windows.positions_1_5.mean_return` |
| Wallet | `ten_to_six_ret` | Same tool, `windows.positions_6_10.mean_return` |
| Wallet | `fifteen_to_eleven_ret` | Same tool, `windows.positions_11_15.mean_return` |
| Wallet | `time_since_last_trade` | `wallet_rolling_returns.seconds_since_latest_project_buy`, selected start-of-project definition |
| Wallet | `time_since_first_trade` | `wallet_rolling_returns.seconds_since_first_project_buy` |
| Coin | `launch_bundle` | `token_early_buy_signals.launch_block_non_creator_buy` (signal row). A single observed non-creator SOL buy in the launch block sets `matched` to true. |
| Coin | `sniper_bot` | `token_early_buy_signals.first_five_blocks_non_creator_buy` (signal row). A non-creator SOL buy 1–5 blocks after launch sets `matched` to true. |
| Coin | `bump_bot` | `token_bump_evidence.matched`, transfer-linked group score >50, following the authors’ code |
| Coin | `comment_bot` | `token_comment_bot.matched`, counts of bot-labelled reply rows strictly before the decision; Original applies the paper’s two-positive threshold, while the independent tool defaults to three |
| Coin | `comment_history` | Paginate `token_replies` for structured rows strictly before the decision. Each row includes the reply ID, token address, full author address, timestamp, and text. Original formats UTC text as `YYYY-MM-DD HH:MM:SS - author[:6]: text`. The table has posting timestamps, but no chain block or edit history; a prior row therefore reflects the current export’s text, not a verifiable historical revision. |
| Coin | Candlestick image | `token_candlestick_chart.image_url` (PNG); `token_ohlcv` for original-resolution numerical bars |
| Timing | `first_txn_price` | `timing_amount_quantity.unit_price_usd_context` |
| Timing | `first_txn_amount` | `timing_amount_quantity.amount_usd` |
| Timing | `first_txn_quantity` | `timing_amount_quantity.token_quantity` |

Wallet mean and window returns are proceeds-to-cost multiples (1.0 at
break-even) based on the completed rounds of each token. Standard deviation
and the t-statistic use net returns. A sale leaving at most 1% of the round's
peak quantity settles it. A later open round has its own cash flows and peak.
The three recent windows rank eligible tokens by their first buy, newest first.
Later closes and reopens preserve the token's original rank relative to the other projects.
The additional open-position evidence includes separate SOL and USD marks and
return multiples. Historical Wallet return statistics retain their USD basis.

These are equivalent **input slots**, not a promise of equal historical values
or non-null results for every sample. The point-in-time wallet cohort, bump
ordering and candle construction differ from the frozen snapshots. The trigger
is itself observable; every other input is restricted to the visible prefix.
Original formats wallet and first-buy fields like `mas_batch.py` (round
to two decimals, whole seconds/counts, price in `.2e` notation). The
paper's first matching swap can be a sale; MEMEBench consistently uses the
issued first buy. Original uses only USD returns already realized by then,
not outcomes of trades left open at the cutoff and not the paper's
simulated copier returns. Coin evidence uses the live launch and bump
predicates on the same visible prefix. A later rule hit cannot set a
paper flag for the earlier decision. The PNG is rendered anew from
point-in-time candles, not copied from the paper or the V9 archive.
Missing measurements or unresolved flags are `Unavailable`, not zero
or `No`; a missing chart has a null `image_url`. Only the trusted runner
receives the coverage and provenance summary.

`last_ret` (if inspecting the broader archive) already has a current analogue in
`wallet_rolling_returns.latest_project_return`; elapsed launch time is derived
from the known launch timestamp and the decision timestamp. The legacy wash
label and total bot-comment counts are not prompt fields. Do not equate the
bump tool to general wash trading, or reconstruct a total from early-stop
annotations. Future outcomes, split markers, and diagnostic metadata stay
outside model inputs.


## Comment threshold and availability

The independent benchmark flags **three or more** classified bot comments
strictly before the decision. CopyTradingOriginal uses **more than one**,
following [paper v3 §4.3.4](https://arxiv.org/html/2601.08641v3#S4.SS3.SSS4);
the upstream code's earliest single-positive shortcut is different from
the paper. Both count rows even when text or author repeats. Original uses
the current `is_bot_comment_response` tags in `replies.parquet` and returns
`Yes` once two positives are known, `No` only when fewer than two remain
possible, and `Unavailable` otherwise.
With legacy releases the first-positive run supplies sparse labels, not a
complete count. A count is exact only when `unknown_reply_count` is zero.

Historical coverage audit under the **previous one-positive rule**, not results
for the current threshold: on 1,000 deterministic all-mints samples (seed 42,
default minimum of 16 prior wallet tokens; staged all-mints release), it found:

| Cohort | Positive | Fully annotated negative | No visible comments | Unknown with visible comments |
| --- | ---: | ---: | ---: | ---: |
| Paper | 53 | 2 | 19 | 0 |
| Non-paper | 0 | 0 | 126 | 800 |

This is sample coverage, not a performance result. Annotation availability
can distinguish cohorts even without an explicit paper flag. Report coverage
by cohort in comparisons; for all-mints generalization, use a matching
annotation-disabled arm or expand the offline labels before treating the
signal as uniformly available.
