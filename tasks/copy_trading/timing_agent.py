"""Timing agent for the historical MEMEBench copy-trading task.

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
    from ._timing_display import timing_display
else:  # Also support adding this task directory to sys.path.
    from _agent_contract import run_agent
    from _timing_display import timing_display

SYSTEM = ('You are a professional on-chain analyst specializing in memecoin copy trading timing. '
 'You will be given timing features of a targeted wallet in a memecoin. Your task is to '
 'assess whether the wallet is suitable for copy trading in this memecoin.')

USER_TEMPLATE = ('Trader Purchase Price: {first_txn_price}\n'
 'Trader Purchase Amount: {first_txn_amount}\n'
 'Trader Purchase Quantity: {first_txn_quantity}')

OUTPUT_SCHEMA = {'name': 'timing_agent',
 'schema': {'type': 'object',
            'properties': {'reasoning': {'type': 'object',
                                         'properties': {'Trader Purchase Price': {'type': 'string'},
                                                        'Trader Purchase Amount': {'type': 'string'},
                                                        'Trader Purchase Quantity': {'type': 'string'},
                                                        'Summary': {'type': 'string'}},
                                         'required': ['Trader Purchase Price',
                                                      'Trader Purchase Amount',
                                                      'Trader Purchase Quantity',
                                                      'Summary'],
                                         'additionalProperties': False},
                           'result': {'type': 'boolean'}},
            'required': ['reasoning', 'result'],
            'additionalProperties': False},
 'strict': True}

_GUIDANCE = ('The selected timing direction uses first-buy USD amount and token quantity; price is context only. '
 'If available, call timing_amount_quantity. The rule qualifies only if both values are above their frozen TRAIN Q25. '
 'Use the tool’s matched field for the unrounded comparison. '
 'A missing training profile means the rule is unscored. This sample is an observed first BUY.')


def run(model, sample, tools, *, features=None):
    """Call model(system=..., user=..., tools=...) and return its output unchanged.

    Default: original system instruction with an adapted point-in-time user observation.
    For the original user text, supply exactly the substitution fields in USER_TEMPLATE
    via features, already formatted as in upstream scripts/mas_batch.py. The caller owns
    their point-in-time provenance; no missing original inputs are guessed. Model adapters
    can use OUTPUT_SCHEMA for structured responses and handle tool routing themselves.
    """
    return run_agent(model, sample, tools, system=SYSTEM, template=USER_TEMPLATE,
                     schema=OUTPUT_SCHEMA, guidance=_GUIDANCE, features=features,
                     trade_display=timing_display)
