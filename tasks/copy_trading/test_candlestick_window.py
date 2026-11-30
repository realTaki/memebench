"""Pixel and time-slot checks for one-minute candlestick charts."""

import base64
from datetime import datetime, timedelta, timezone
import struct
import unittest
import zlib

import pyarrow as pa

from tools.token_candlestick_chart import token_candlestick_chart


START = datetime(2025, 1, 1, tzinfo=timezone.utc)


def chart(trades, window=None, end=60):
    rows = []
    for minute, price in trades:
        t = START + timedelta(minutes=minute)
        rows.append(dict(bucket_start=t, bucket_end=t + timedelta(minutes=1),
                         price_basis="usd", quote_token_address="USD",
                         open=price, high=price, low=price, close=price))
    return token_candlestick_chart(pa.Table.from_pylist(rows), window_minutes=window,
                                   before=START + timedelta(minutes=end)).to_pylist()[0]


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
        result = chart([(2, 8)], window=4, end=3.5)
        self.assertEqual((result["n_drawn_bars"], result["n_empty_markers"]), (1, 1))
        self.assertEqual(chart([(4, 9)], window=3, end=3)["n_empty_markers"], 0)

    def test_compressed_overview_and_bounded_dense_window(self):
        self.assertEqual(chart([(0, 7), (1, 8)])["image_url"], chart([(0, 7), (59, 8)])["image_url"])
        trades = [(i, 8) for i in range(1440)]
        for window in (None, 1440):
            result = chart(trades, window=window, end=1440)
            self.assertEqual((result["n_source_bars"], result["n_drawn_bars"]), (1440, 120))
