"""The two published few-shot demonstrations per role, in author order.

Messages: lyc0603/copytrading @ b1cb1bc39974f07fce0f44c343975715215508d3,
scripts/prompt.py (SHA-256 a2bfa331d235e2a583ecbbc3495f24f9648b871e51921bb82b77c3c953026de3), COT_*_AGENT.
Coin content loaded from figures/comment in lyc0603/meme @ 3c899a1fdc991d92986b6fb8cfd6039e4d2ca810.
Coin chart URLs in _EXAMPLES retain the exact upstream values; Responses
uses the equivalent immutable URL for each chart in that asset revision.

Static upstream examples are not evaluator labels or current fixture fields.
"""
# MIT License
#
# Copyright (c) 2026 Yichen Luo
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
# The two Coin comments came from the same author's MIT-licensed
# lyc0603/meme source tree, copyright (c) 2025 Yichen Luo.

_ASSET_REV = "3c899a1fdc991d92986b6fb8cfd6039e4d2ca810"
_SOURCE_IMAGE_ROOT = "https://raw.githubusercontent.com/lyc0603/meme/refs/heads/main/figures/candle/"
_PINNED_IMAGE_ROOT = f"https://raw.githubusercontent.com/lyc0603/meme/{_ASSET_REV}/figures/candle/"

# Materialized from upstream format calls, keeping message order, exact text,
# assistant JSON strings and original image URLs. Not fetched at runtime.
_EXAMPLES = {'coin': [{'role': 'user',
           'content': [{'type': 'text',
                        'text': 'Transaction Features:\n'
                                'Bundle Bot: No\n'
                                'Sniper Bot: No\n'
                                'Bump Bot: Yes\n'
                                'Comment Bot: Yes\n'
                                'Comment History: 2025-01-17 15:06:36 - 3yxCdw: Makers missing? Upgrade your '
                                'strategy now!\n'
                                '2025-01-17 15:06:48 - 11fVhc: Sending or holding back? Listen to me.\n'
                                '2025-01-17 15:06:56 - 11fVhc: Sending or holding back? Listen to me.\n'
                                '2025-01-17 15:09:04 - 7xA7Ak: MAO DEX PAID\n'
                                '2025-01-17 15:10:11 - 7xA7Ak: DEX PAIID\n'
                                '2025-01-17 15:10:17 - 7ANCfK: SENDOOR\n'
                                '2025-01-17 15:10:24 - HzEZd5: LFG\n'
                                '2025-01-17 15:10:26 - 5CQ8cx: should i risk loosing 1 sol or winning 100 '
                                'sol?\n'
                                '2025-01-17 15:10:31 - 2KDb94: We are in koth soon\n'
                                '2025-01-17 15:10:34 - AZuovm: In koth soon and this really might be alpha, '
                                'check the big wallets they are rich as fuck\n'
                                '2025-01-17 15:10:37 - 7XUVdw: guys if this is alpha then we are all gonna '
                                'get rich\n'
                                '2025-01-17 15:10:42 - 5xt2bq: Guys this feels like a sendorrrr\n'
                                '2025-01-17 15:10:46 - 2qxN2k: You’re gonna want to add more to your bags\n'
                                '2025-01-17 15:10:49 - DuB2aT: dex rly is paid lmao\n'
                                '2025-01-17 15:11:02 - AHnBPd: THE MORE WE ARE ACTIVE THE MORE PEOPLE WILL '
                                'SEE US\n'
                                '2025-01-17 15:11:03 - Gwc3rA: LIKE ALL THE COMMENTS AND BE ACTIVE '
                                'SENDOOOOOOOOR\n'
                                '2025-01-17 15:11:08 - 351WTp: DEX PAID FUCKING SENDOR\n'
                                '2025-01-17 15:11:13 - 7Lra1B: Blast off!\n'
                                '2025-01-17 15:11:23 - 8N4cPF: Come on radium\n'
                                '2025-01-17 15:11:27 - 9jVF7A: Moon or bust!\n'
                                '2025-01-17 15:11:37 - GoesUm: LETS SEND IT, EASYYY\n'
                                '2025-01-17 15:11:41 - 8SyJFD: Sure to succeed\n'
                                '2025-01-17 15:11:44 - ejMzuA: this will moon after ray\n'
                                '2025-01-17 15:11:46 - 5LtMgm: join guys\n'
                                '2025-01-17 15:11:51 - 8SyJFD: Sure to succeed\n'
                                '2025-01-17 15:11:53 - CQh4nj: Bought this dip. Lets send it\n'
                                '2025-01-17 15:11:57 - Bw2CJ6: Parabolic move!\n'
                                '2025-01-17 15:12:01 - 3H9Lbr: Let’s gooo!\n'
                                '2025-01-17 15:12:06 - FV7PJ5: Haha, all aboard the hype train\n'
                                '2025-01-17 15:12:09 - EMnyKh: I been waiting all month for something sweet '
                                'like this\n'
                                '2025-01-17 15:12:13 - GTpLxD: Diamond hands 💎\n'
                                '2025-01-17 15:12:24 - PuXy2M: We gonna make money with this shit\n'
                                '2025-01-17 15:12:25 - 77NKD5: chart is fck beautiful, higher my cat\n'
                                '2025-01-17 15:12:40 - MJjgkx: socials check out, dev team seem legit as '
                                'LFG\n'
                                '2025-01-17 15:12:48 - EdXfAY: Good shit bought more\n'
                                '2025-01-17 15:12:50 - 8CBrz4: send thhis gem\n'
                                '2025-01-17 15:12:56 - FnNQMy: BASED DEV WE SENDDING\n'
                                '2025-01-17 15:12:58 - 619Rxp: SENDOOR\n'
                                '2025-01-17 15:13:07 - 5zduWP: should i risk loosing 1 sol or winning 100 '
                                'sol?\n'
                                '2025-01-17 15:13:16 - 3dmkm6: guys if this is alpha then we are all gonna '
                                'get rich\n'
                                '2025-01-17 15:13:16 - 3oMjR7: We are in koth soon\n'
                                '2025-01-17 15:13:18 - 8xiLxW: In koth soon and this really might be alpha, '
                                'check the big wallets they are rich as fuck\n'
                                '2025-01-17 15:13:21 - 4tFacf: Guys this feels like a sendorrrr\n'
                                '2025-01-17 15:13:25 - 4QF2eq: You’re gonna want to add more to your bags\n'
                                '2025-01-17 15:13:32 - HTF67g: dex rly is paid lmao\n'
                                '2025-01-17 15:13:33 - CYjG9c: dex paid. send it\n'
                                '2025-01-17 15:14:01 - 7ANCfK: SENDOOR\n'
                                '2025-01-17 15:14:11 - HzEZd5: LFG\n'
                                '2025-01-17 15:14:21 - 5CQ8cx: should i risk loosing 1 sol or winning 100 '
                                'sol?\n'
                                '2025-01-17 15:14:29 - 2KDb94: We are in koth soon\n'
                                '2025-01-17 15:14:43 - AZuovm: In koth soon and this really might be alpha, '
                                'check the big wallets they are rich as fuck\n'
                                '2025-01-17 15:14:51 - 7XUVdw: guys if this is alpha then we are all gonna '
                                'get rich\n'
                                '2025-01-17 15:15:06 - 5xt2bq: Guys this feels like a sendorrrr\n'
                                '2025-01-17 15:15:15 - 2qxN2k: You’re gonna want to add more to your bags\n'
                                '2025-01-17 15:15:21 - DuB2aT: dex rly is paid lmao\n'
                                '2025-01-17 15:15:31 - 9irvpq: dex paid. send it\n'
                                '2025-01-17 15:15:42 - AHnBPd: THE MORE WE ARE ACTIVE THE MORE PEOPLE WILL '
                                'SEE US\n'
                                '2025-01-17 15:15:53 - Gwc3rA: LIKE ALL THE COMMENTS AND BE ACTIVE '
                                'SENDOOOOOOOOR\n'
                                '2025-01-17 15:16:02 - 351WTp: DEX PAID FUCKING SENDOR\n'
                                '2025-01-17 15:16:47 - 8N4cPF: Come on radium\n'
                                '2025-01-17 15:16:52 - 9jVF7A: Moon or bust!\n'
                                '2025-01-17 15:17:02 - 5jvA6m: DEX is paid 👏💪👊💥\n'
                                '2025-01-17 15:17:18 - 8SyJFD: Sure to succeed\n'
                                '2025-01-17 15:17:23 - GoesUm: LETS SEND IT, EASYYY\n'
                                '2025-01-17 15:17:35 - ejMzuA: this will moon after ray\n'
                                '2025-01-17 15:17:44 - 5LtMgm: join guys\n'
                                '2025-01-17 15:18:01 - CQh4nj: Bought this dip. Lets send it\n'
                                '2025-01-17 15:18:17 - Bw2CJ6: Parabolic move!\n'
                                '2025-01-17 15:18:22 - 3H9Lbr: Let’s gooo!\n'
                                '2025-01-17 15:18:32 - FV7PJ5: Haha, all aboard the hype train\n'
                                '2025-01-17 15:18:42 - EMnyKh: I been waiting all month for something sweet '
                                'like this\n'
                                '2025-01-17 15:18:56 - GTpLxD: Diamond hands 💎\n'
                                '2025-01-17 15:19:14 - PuXy2M: We gonna make money with this shit\n'
                                '2025-01-17 15:19:25 - 77NKD5: chart is fck beautiful, higher my cat\n'
                                '2025-01-17 15:19:51 - MJjgkx: socials check out, dev team seem legit as '
                                'LFG\n'
                                '2025-01-17 15:20:11 - EdXfAY: Good shit bought more\n'
                                '2025-01-17 15:20:25 - 8CBrz4: send thhis gem\n'
                                '2025-01-17 15:20:34 - FnNQMy: BASED DEV WE SENDDING\n'
                                '2025-01-17 15:20:46 - 619Rxp: SENDOOR\n'
                                '2025-01-17 15:21:06 - 5zduWP: should i risk loosing 1 sol or winning 100 '
                                'sol?\n'
                                '2025-01-17 15:21:13 - 3oMjR7: We are in koth soon\n'
                                '2025-01-17 15:21:38 - 3dmkm6: guys if this is alpha then we are all gonna '
                                'get rich\n'
                                '2025-01-17 15:21:41 - 4tFacf: Guys this feels like a sendorrrr\n'
                                '2025-01-17 15:21:52 - 4QF2eq: You’re gonna want to add more to your bags\n'
                                '2025-01-17 15:22:04 - HTF67g: dex rly is paid lmao\n'
                                '2025-01-17 15:22:24 - CYjG9c: dex paid. send it\n'},
                       {'type': 'image_url',
                        'image_url': {'url': 'https://raw.githubusercontent.com/lyc0603/meme/refs/heads/main/figures/candle/2F84uaBysP4sD7Qby33fAM9RrSzhcR9KWrUT1ixwpump_6RWPsWL82zshgpxJCQ2Z7rr57njQxz3LVPVBG5qbM1Yi.png',
                                      'detail': 'high'}}]},
          {'role': 'assistant',
           'content': '{"reasoning":{"Bundle Bot":"Required check: Bundle Bot must be \'No\'. Observed '
                      'Bundle Bot = \'No\'. Since \'No\' == \'No\', this check passed.","Candlestick '
                      'Pattern":"Required check: Candlestick chart should show gradual and sustained price '
                      'discovery (no single-candle spike-and-dump signature). Observed pattern = gradual '
                      'increase. This check passed.","Sniper Bot":"Auxiliary check: Sniper Bot ideally '
                      "'No'. Observed Sniper Bot = 'No'. This auxiliary check passed, reducing early "
                      'predatory trading risk.","Bump Bot":"Auxiliary check: Bump Bot may be \'Yes\' as a '
                      "supportive visibility signal but is not required. Observed Bump Bot = 'Yes'. Treat as "
                      'weakly supportive.","Comments":"Auxiliary check: Engagement should show sustained '
                      "activity, discounting repetitive spam. Observed Comment Bot = 'Yes'. Treat bot "
                      'presence as a caution, but if the comment history contains non-boilerplate '
                      'discussion, it can still provide weak support. Overall: weakly supportive / '
                      'non-decisive.","Summary":"All required checks passed (Bundle Bot absent; chart shows '
                      'gradual upward trend). Auxiliary signals do not contradict the decision. Classify as '
                      'a good investment opportunity."},"result":true}'},
          {'role': 'user',
           'content': [{'type': 'text',
                        'text': 'Transaction Features:\n'
                                'Bundle Bot: Yes\n'
                                'Sniper Bot: Yes\n'
                                'Bump Bot: No\n'
                                'Comment Bot: No\n'
                                'Comment History: '},
                       {'type': 'image_url',
                        'image_url': {'url': 'https://raw.githubusercontent.com/lyc0603/meme/refs/heads/main/figures/candle/2f6Qh5c2UjiBKEe7oaifJLpdU52JSoQmhfCDGu3Epump_DQjaat2dDjZvyADdBKmuFzBWU9ey9M7yCVhK4MdSPTXE.png',
                                      'detail': 'high'}}]},
          {'role': 'assistant',
           'content': '{"reasoning":{"Bundle Bot":"Required check: Bundle Bot must be \'No\'. Observed '
                      'Bundle Bot = \'Yes\'. Since \'Yes\' != \'No\', this check failed.","Candlestick '
                      'Pattern":"Required check: Candlestick chart should show gradual and sustained price '
                      'discovery. Observed pattern = one large green candle (pump-like move). This check '
                      'failed.","Sniper Bot":"Auxiliary check: Sniper Bot ideally \'No\'. Observed Sniper '
                      "Bot = 'Yes'. This is a negative auxiliary signal (predatory early trading "
                      'risk).","Bump Bot":"Auxiliary check: Bump Bot may be \'Yes\' as supportive but is not '
                      'required. Observed Bump Bot = \'No\'. Not supportive.","Comments":"Auxiliary check: '
                      "Engagement should show sustained activity. Observed Comment Bot = 'No'. Without "
                      'strong engagement evidence in comment history, treat as '
                      'non-supportive.","Summary":"One or more required checks failed (Bundle Bot present '
                      'and pump-like price action). Auxiliary signals do not offset these failures. Classify '
                      'as a poor investment opportunity."},"result":false}'}],
 'wallet': [{'role': 'user',
             'content': [{'type': 'text',
                          'text': 'T-statistic of Returns: 24.39\n'
                                  'Average Return: 1.25\n'
                                  'Return Standard Deviation: 0.84\n'
                                  'Number of Trades: 4114\n'
                                  'Five-to-One Return: 1.14\n'
                                  'Ten-to-Six Return: 1.79\n'
                                  'Fifteen-to-Eleven Return: 1.48\n'
                                  'Time Since Last Trade: 371\n'
                                  'Time Since First Trade: 19118974\n'
                                  "Based on these features, determine whether the wallet's next trade will "
                                  'be profitable so that a user can copy trade from it.'}]},
            {'role': 'assistant',
             'content': '{"reasoning":{"Statistical Significance":"Gate check: require t-statistic > 1.645 '
                        '(one-tailed 5%). Observed t-statistic = 24.39. Since 24.39 > 1.645, the gate '
                        'passes.","Profitability":"Check average return > 1.0. Observed average return = '
                        '1.25. Since 1.25 > 1.0, this check passes.","Risk Profile":"Check standard '
                        'deviation < 1.0. Observed std = 0.84. Since 0.84 < 1.0, this check '
                        'passes.","Temporal Robustness":"Check multi-horizon consistency: require 5-to-1, '
                        '10-to-6, and 15-to-11 returns all > 1.0. Observed (1.14, 1.79, 1.48). All exceed '
                        '1.0, so this check passes.","Statistical Robustness":"Check sample size: require '
                        'num_trades > 1000. Observed num_trades = 4114. Since 4114 > 1000, this check '
                        'passes.","Activity and Longevity":"Auxiliary checks: (i) recency require '
                        'time_since_last_trade < 86400 seconds; observed 371 < 86400 so recency passes. (ii) '
                        'longevity prefer time_since_first_trade > 31536000 seconds; observed 19118974 < '
                        '31536000 so longevity fails. Longevity is treated as a preference, not a '
                        'veto.","Summary":"All core checks pass (statistical significance, profitability, '
                        'risk control, multi-horizon robustness, and sufficient sample size). The wallet is '
                        'attractive for copy trading despite not meeting the one-year longevity '
                        'preference."},"result":true}'},
            {'role': 'user',
             'content': [{'type': 'text',
                          'text': 'T-statistic of Returns: 0.45\n'
                                  'Average Return: 1.0\n'
                                  'Return Standard Deviation: 0.31\n'
                                  'Number of Trades: 461\n'
                                  'Five-to-One Return: 0.98\n'
                                  'Ten-to-Six Return: 1.11\n'
                                  'Fifteen-to-Eleven Return: 0.88\n'
                                  'Time Since Last Trade: 10\n'
                                  'Time Since First Trade: 15449\n'
                                  "Based on these features, determine whether the wallet's next trade will "
                                  'be profitable so that a user can copy trade from it.'}]},
            {'role': 'assistant',
             'content': '{"reasoning":{"Statistical Significance":"Gate check: require t-statistic > 1.645 '
                        '(one-tailed 5%). Observed t-statistic = 0.45. Since 0.45 < 1.645, the gate '
                        'fails.","Profitability":"Check average return > 1.0. Observed average return = '
                        '1.00. Since 1.00 is not greater than 1.0, this check fails.","Risk Profile":"Check '
                        'standard deviation < 1.0. Observed std = 0.31. This passes, but low volatility '
                        'without profitability is not sufficient.","Temporal Robustness":"Check '
                        'multi-horizon consistency: require all horizons > 1.0. Observed (0.98, 1.11, 0.88). '
                        'Since multiple horizons are below 1.0, this check fails.","Statistical '
                        'Robustness":"Check sample size: require num_trades > 1000. Observed num_trades = '
                        '461. Since 461 < 1000, this check fails.","Activity and Longevity":"Auxiliary '
                        'checks: recency 10 < 86400 passes; longevity 15449 < 31536000 fails. Auxiliary '
                        'signals cannot compensate for failed core checks.","Summary":"The '
                        'statistical-significance gate fails and robustness checks do not support reliable '
                        'profitability. The wallet is unsuitable for next-trade copy '
                        'trading."},"result":false}'}],
 'timing': [{'role': 'user',
             'content': [{'type': 'text',
                          'text': 'Trader Purchase Price: 4.95e-06\n'
                                  'Trader Purchase Amount: 99.65\n'
                                  'Trader Purchase Quantity: 6026170.61'}]},
            {'role': 'assistant',
             'content': '{"reasoning":{"Trader Purchase Price":"Check whether the purchase price is lower '
                        'than 1.13e-05. Observed value is 4.95e-06. Since 4.95e-06 < 1.13e-05, this check '
                        'passed.","Trader Purchase Amount":"Check whether the purchase amount is less than '
                        '167.12. Observed value is 99.65. Since 99.65 < 167.12, this check passed.","Trader '
                        'Purchase Quantity":"Check whether the purchase quantity is less than 20922965.16. '
                        'Observed value is 6026170.61. Since 6026170.61 < 20922965.16, this check '
                        'passed.","Summary":"All checks passed, indicating a suitable timing for copy '
                        'trading."},"result":true}'},
            {'role': 'user',
             'content': [{'type': 'text',
                          'text': 'Trader Purchase Price: 1.19e-05\n'
                                  'Trader Purchase Amount: 661.21\n'
                                  'Trader Purchase Quantity: 55153573.25'}]},
            {'role': 'assistant',
             'content': '{"reasoning":{"Trader Purchase Price":"Check whether the purchase price is lower '
                        'than 1.13e-05. Observed value is 1.19e-05. Since 1.19e-05 > 1.13e-05, this check '
                        'failed.","Trader Purchase Amount":"Check whether the purchase amount is less than '
                        '167.12. Observed value is 661.21. Since 661.21 > 167.12, this check '
                        'failed.","Trader Purchase Quantity":"Check whether the purchase quantity is less '
                        'than 20922965.16. Observed value is 55153573.25. Since 55153573.25 > 20922965.16, '
                        'this check failed.","Summary":"One or more checks failed, indicating an unsuitable '
                        'timing for copy trading."},"result":false}'}]}


def responses_examples(role):
    """Make fresh, role-specific input messages without I/O."""
    messages = []
    for turn in _EXAMPLES[role]:
        if turn["role"] == "assistant":
            # Responses explicitly accepts text for assistant history; these
            # examples are not previous Responses IDs or generated output items.
            messages.append({"type":"message", "role":"assistant", "content":turn["content"]})
            continue
        parts = []
        for part in turn["content"]:
            if part["type"] == "text":
                parts.append({"type":"input_text", "text":part["text"]})
            else:
                img = part["image_url"]
                assert role == "coin" and img["url"].startswith(_SOURCE_IMAGE_ROOT)
                parts.append({"type":"input_image",
                              "image_url":_PINNED_IMAGE_ROOT + img["url"].removeprefix(_SOURCE_IMAGE_ROOT),
                              "detail":img["detail"]})
        messages.append({"type":"message", "role":"user", "content":parts})
    return messages
