"""Pixel, elapsed-time and point-in-time checks for candlestick charts."""

import base64
from datetime import datetime, timedelta, timezone
import struct
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import zlib

import pyarrow as pa
import pyarrow.compute as pc

from tools.token_candlestick_chart import _overview_period, chart_from_history, token_candlestick_chart


START = datetime(2025, 1, 1, tzinfo=timezone.utc)


def chart(trades, window=None, end=60, period=None):
    rows = []
    for minute, price in trades:
        t = START + timedelta(minutes=minute)
        rows.append(dict(bucket_start=t, bucket_end=t + timedelta(minutes=1),
                         price_basis="usd", quote_token_address="USD",
                         open=price, high=price, low=price, close=price))
    return token_candlestick_chart(pa.Table.from_pylist(rows), window_minutes=window,
                                   before=START + timedelta(minutes=end), interval_seconds=period).to_pylist()[0]


def pixel_reader(result):
    png = base64.b64decode(result["image_url"].split(",")[1])
    w, h = struct.unpack_from(">II", png, 16)
    offset = 8
    compressed = bytearray()
    while offset < len(png):
        length, kind = struct.unpack_from(">I4s", png, offset)
        if kind == b"IDAT":
            compressed.extend(png[offset + 8:offset + 8 + length])
        offset += length + 12
    raw = zlib.decompress(compressed)
    def pixel(x, y):
        offset = y * (w * 3 + 1) + 1 + x * 3
        return tuple(raw[offset:offset + 3])
    return pixel


class CandleWindowTest(unittest.TestCase):
    def test_empty_marker_and_flat_trade_have_distinct_strokes(self):
        result = chart([(0, 10), (2, 10)], window=3, end=3)
        self.assertEqual((result["n_source_bars"], result["n_drawn_bars"], result["n_empty_markers"]),
                         (2, 2, 1))
        pixel = pixel_reader(result)
        for y in (159, 160, 161):
            self.assertEqual(pixel(134, y), (0, 136, 97))
        self.assertEqual(pixel(362, 160), (99, 107, 119))
        self.assertNotEqual(pixel(362, 159), (99, 107, 119))
        self.assertNotEqual(pixel(362, 161), (99, 107, 119))

    def test_edges_and_partial_last_minute(self):
        result = chart([(-2, 7), (3, 9)], window=3, end=3)
        self.assertEqual((result["n_drawn_bars"], result["n_empty_markers"], result["max_price"]),
                         (0, 3, 7))
        result = chart([(2.5, 8)], window=4, end=3.5)
        self.assertEqual((result["n_drawn_bars"], result["n_empty_markers"]), (1, 0))
        self.assertEqual(chart([(4, 9)], window=3, end=3)["n_empty_markers"], 0)

    def test_elapsed_time_overview_and_exact_window_period(self):
        self.assertNotEqual(chart([(0, 7), (1, 8)])["image_url"], chart([(0, 7), (59, 8)])["image_url"])
        trades = [(i, 8) for i in range(1440)]
        overview = chart(trades, end=1440)
        self.assertEqual((overview["interval_seconds"], overview["n_drawn_bars"]), (900, 96))
        for period, count in [(60, 1440), (300, 288)]:
            fixed = chart(trades, window=1440, end=1440, period=period)
            self.assertEqual((fixed["n_time_slots"], fixed["n_drawn_bars"]), (count, count))

    def test_overview_period_uses_elapsed_time(self):
        for minutes, period in [(5, 30), (120, 60), (1440, 900), (2880, 1800), (5760, 3600)]:
            self.assertEqual(_overview_period(minutes * 60_000_000), period)

    def test_raw_swaps_respect_window_edges_and_subminute_bins(self):
        # The window begins at :00.500000. The trade one microsecond before
        # it can seed an empty slot, but cannot enter the first traded candle.
        start = START + timedelta(microseconds=500000)
        end = start + timedelta(minutes=1)
        events = [(-0.000001, 99), (0, 10), (29, 12), (30, 11), (59, 15), (60, 101)]
        rows = [dict(block_timestamp=start + timedelta(seconds=t), block_id=i + 1,
                     ez_swaps_id=str(i), tx_id=str(i), log_index=0, input_token_address="SOL",
                     output_token_address="mint", input_amount=1., output_amount=1.,
                     input_amount_usd=price, output_amount_usd=price)
                for i, (t, price) in enumerate(events)]
        table = pa.Table.from_pylist(rows)
        reader = SimpleNamespace(schema=table.schema, read_trading_history=lambda mint, t:
                                 table.filter(pc.less(table["block_timestamp"], t)))
        launch = pa.Table.from_pylist([dict(launch_timestamp=START, launch_block_id=0)])
        with patch("tools.token_ohlcv.token_launches", return_value=launch):
            row, = chart_from_history(None, reader, "mint", end + timedelta(days=1), before_block=100,
                                      window_minutes=1, interval_seconds=30, window_end=end).to_pylist()
        self.assertEqual((row["range_start"], row["range_end"]), (start.isoformat(), end.isoformat()))
        self.assertEqual((row["n_source_bars"], row["n_drawn_bars"], row["n_time_slots"]), (2, 2, 2))
        self.assertEqual((row["min_price"], row["max_price"]), (10., 15.))
        with self.assertRaisesRegex(ValueError, "before the decision"):
            chart_from_history(None, reader, "mint", START, before_block=100,
                               window_minutes=1, window_end=end)
