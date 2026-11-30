"""Coin agent for the historical MEMEBench copy-trading task.

The system instruction, user template and output schema come unchanged from
lyc0603/copytrading, scripts/prompt.py @ b1cb1bc39974f07fce0f44c343975715215508d3
(MIT license reproduced below). No chart, upstream few-shot examples or labels are injected.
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

if __package__:
    from ._agent_contract import run_agent
else:  # Also support adding this task directory to sys.path.
    from _agent_contract import run_agent

SYSTEM = ('You are a professional on-chain analyst specializing in meme coin investment potential. '
 'You will be given various transaction features, candlestick chart, and comment history '
 'related to a meme coin. Your task is to assess whether the meme coin is a good '
 'investment opportunity.')

USER_TEMPLATE = ('Transaction Features:\n'
 'Bundle Bot: {launch_bundle}\n'
 'Sniper Bot: {sniper_bot}\n'
 'Bump Bot: {bump_bot}\n'
 'Comment Bot: {comment_bot}\n'
 'Comment History: {comment_history}')

OUTPUT_SCHEMA = {'name': 'coin_agent',
 'schema': {'type': 'object',
            'properties': {'reasoning': {'type': 'object',
                                         'properties': {'Bundle Bot': {'type': 'string'},
                                                        'Candlestick Pattern': {'type': 'string'},
                                                        'Sniper Bot': {'type': 'string'},
                                                        'Bump Bot': {'type': 'string'},
                                                        'Comments': {'type': 'string'},
                                                        'Summary': {'type': 'string'}},
                                         'required': ['Bundle Bot',
                                                      'Candlestick Pattern',
                                                      'Sniper Bot',
                                                      'Bump Bot',
                                                      'Comments',
                                                      'Summary'],
                                         'additionalProperties': False},
                           'result': {'type': 'boolean'}},
            'required': ['reasoning', 'result'],
            'additionalProperties': False},
 'strict': True}

_GUIDANCE = (
    'Use token_history, token_launches, token_transfers and token_replies to assess the token. '
    'Read comment history from structured reply rows. Use the full user_address to compare authors. '
    'Use token_early_buy_signals for observed bundle and sniper rule hits and token_ohlcv for observed chart bars. '
    'Use token_candlestick_chart for an adaptive full-history PNG with price candles and SOL volume bars. For a fixed view specify window_minutes and interval_seconds. '
    'Use token_gradual_bundle_evidence to inspect target-token transfers and staggered buys. '
    'These are leads, not a gradual-bundle label, proof of shared wallet ownership, or evidence of SOL funding. '
    'Use token_bump_evidence for the transfer-linked group rule (score > 50). Transfers can link paid collaborators. '
    'Use token_comment_bot for strictly prior bot-comment counts. matched is true at 3 positives; with unknown replies the count is a lower bound and the threshold can be null. '
    'A bump signal describes a repeated trading pattern, not proof of wash trading; unknown is not negative. '
    'Use reply text and chart shape as contextual evidence, with uncertainty for missing records.'
)


def run(model, sample, tools, *, features=None):
    """Call model(system=..., user=..., tools=...) and return its output unchanged.

    Default: original system instruction with an adapted point-in-time user observation.
    For the original user text, supply exactly the substitution fields in USER_TEMPLATE
    via features, already formatted as in upstream scripts/mas_batch.py. The caller owns
    their point-in-time provenance; no missing original inputs are guessed. Model adapters
    can use OUTPUT_SCHEMA for structured responses and handle tool routing themselves.
    """
    return run_agent(model, sample, tools, system=SYSTEM, template=USER_TEMPLATE,
                     schema=OUTPUT_SCHEMA, guidance=_GUIDANCE, features=features)
