"""The live Timing prompt and tool share units, while the gate uses raw values."""

import json
import unittest

from tasks.copy_trading import timing_agent
from tasks.copy_trading._timing_display import timing_display
from tasks.copy_trading.benchmark import AgentView, Evaluation


class TimingDisplayTests(unittest.TestCase):
    def test_prompt_and_tool_at_rounded_threshold(self):
        trade = dict(amount_usd=100.004, token_quantity=1234000001., unit_price_usd=1.234e-8)
        sample = dict(sample_id="s", first_trade=trade, token_address="t", wallet_address="w",
                      first_buy_block_id=1, first_buy_timestamp="2025-01-01T00:00:00Z")
        evaluation = Evaluation.__new__(Evaluation)
        evaluation.issued = {"s": (0, 0, sample)}
        evaluation.history_root = None
        evaluation._timing_train_profile = dict(amount_usd_q25=100., token_quantity_q25=1234000000.,
                                               training_revision="test")
        tools = AgentView(evaluation).for_sample("s")
        prompt = timing_agent.run(lambda **request: request["user"], sample, tools)
        displayed = json.loads(prompt.split("\nObservation: ")[1])["first_trade"]
        self.assertEqual(displayed, dict(amount_usd="$100.00", token_quantity="1.234B",
                                         unit_price_usd="$1.234e-8"))
        row, = tools("timing_amount_quantity")["rows"]
        self.assertEqual(row["unit_price_usd_context"], displayed["unit_price_usd"])
        for field in ("amount_usd", "token_quantity"):
            self.assertEqual(row[field], displayed[field])
            self.assertEqual(row[field], row[field + "_q25"])
        self.assertIs(row["matched"], True)
        self.assertEqual(trade["amount_usd"], 100.004)

    def test_small_values_and_suffix_boundaries(self):
        for field, value, expected in (
            ("amount_usd", 127.459, "$127.46"), ("amount_usd", 12346., "$12.35K"),
            ("amount_usd", .00123456, "$0.001235"), ("amount_usd", 999.999, "$1K"),
            ("token_quantity", 999950., "1M"), ("token_quantity", 1.20e9, "1.2B"),
            ("unit_price_usd", .0001, "$0.0001"), ("unit_price_usd", 1.2346e-9, "$1.235e-9"),
            ("token_quantity_q25", 0., "0"), ("unit_price_usd", None, None),
        ):
            with self.subTest(field=field, value=value):
                self.assertEqual(timing_display({field: value})[field], expected)
