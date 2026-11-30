"""Wallet agent for the historical MEMEBench copy-trading task.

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

SYSTEM = ('You are a professional on-chain analyst specializing in meme coin wallets trading '
 "behavior. You will be given features of a wallet's historical meme coin trading "
 "activity. Your task is to assess whether the wallet's next trade will be profitable so "
 'that a user can copy trade from it.')

USER_TEMPLATE = ('T-statistic of Returns: {t_stat}\n'
 'Average Return: {average_ret}\n'
 'Return Standard Deviation: {std_ret}\n'
 'Number of Trades: {num_trades}\n'
 'Five-to-One Return: {five_to_one_ret}\n'
 'Ten-to-Six Return: {ten_to_six_ret}\n'
 'Fifteen-to-Eleven Return: {fifteen_to_eleven_ret}\n'
 'Time Since Last Trade: {time_since_last_trade}\n'
 'Time Since First Trade: {time_since_first_trade}\n'
 "Based on these features, determine whether the wallet's next trade will be profitable so "
 'that a user can copy trade from it.')

OUTPUT_SCHEMA = {'name': 'wallet_agent',
 'schema': {'type': 'object',
            'properties': {'reasoning': {'type': 'object',
                                         'properties': {'Statistical Significance': {'type': 'string'},
                                                        'Profitability': {'type': 'string'},
                                                        'Risk Profile': {'type': 'string'},
                                                        'Temporal Robustness': {'type': 'string'},
                                                        'Statistical Robustness': {'type': 'string'},
                                                        'Activity and Longevity': {'type': 'string'},
                                                        'Summary': {'type': 'string'}},
                                         'required': ['Statistical Significance',
                                                      'Profitability',
                                                      'Risk Profile',
                                                      'Temporal Robustness',
                                                      'Statistical Robustness',
                                                      'Activity and Longevity',
                                                      'Summary'],
                                         'additionalProperties': False},
                           'result': {'type': 'boolean'}},
            'required': ['reasoning', 'result'],
            'additionalProperties': False},
 'strict': True}

_GUIDANCE = ('Use wallet_rolling_returns for numeric evidence and wallet_history for context. '
 'For Number of Trades, use closed_token_count. Count each eligible mint once, starting at its first closed round. '
 'Read mean and latest returns as proceeds-to-cost multiples, with 1.0 at break-even. '
 'Recent return windows rank eligible tokens by their first buy, newest first. '
 'Use seconds_since_latest_project_buy for the time since that newest project started. '
 'A sale leaving at most 1% of the round\'s peak quantity settles it. '
 'Use the USD closed-round statistics for historical project returns. For open positions, '
 'open_rounds reports costs, sale proceeds, market values, and return multiples in SOL and USD.')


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
