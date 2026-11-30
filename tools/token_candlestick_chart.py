# Paper: Table 1 and §5.1.2 treat the candlestick visible at the first trade
# as an input. Upstream: scripts/mas_batch.py supplies a pre-rendered image.
# MEMEBench: render visible local bars on demand; the output occupies the
# same input slot, not the same historical PNG. See implementation_choices.md.

"""Render decision-time candles as an image for multimodal model adapters."""

import base64
import math
import struct
import zlib

import pyarrow as pa

from ._history import _cutoff_ticks

_SOL = "So11111111111111111111111111111111111111112"
_SCHEMA = pa.schema([
    ("image_url", pa.string()), ("price_basis", pa.string()), ("n_source_bars", pa.int64()),
    ("n_drawn_bars", pa.int64()), ("first_bucket_start", pa.string()),
    ("last_bucket_start", pa.string()), ("min_price", pa.float64()), ("max_price", pa.float64()),
    ("status", pa.string()), ("window_minutes", pa.int64()),
    ("minutes_per_display_slot", pa.int64()), ("n_empty_markers", pa.int64()),
])


def _chunk(kind, data):
    return (struct.pack("!I", len(data)) + kind + data
            + struct.pack("!I", zlib.crc32(kind + data)))


def token_candlestick_chart(candles, *, window_minutes=None, before=None):
    """Use one price series; coalesce neighboring bars when the image is dense.

    Input is the decision-time token_ohlcv table. Metadata reports the scale
    and ranges. A fixed window takes minute OHLCV already cut off at before.
    It includes the current partial UTC minute when the cutoff is unaligned.
    """
    rows = sorted((x for x in candles.to_pylist()
                   if all(math.isfinite(x[k]) and x[k] > 0
                          for k in ("open", "high", "low", "close"))),
                  key=lambda x: x["bucket_start"])
    if window_minutes is not None:
        if type(window_minutes) is not int or not 1 <= window_minutes <= 2**63 - 1 or before is None:
            raise ValueError("fixed charts require positive int64 window_minutes and a decision cutoff")
        end_minute = (_cutoff_ticks(before, "s") + 59) // 60
        start_minute = end_minute - window_minutes
        rows = [r for r in rows if _cutoff_ticks(r["bucket_start"], "s") // 60 < end_minute]
        if any((r["bucket_end"] - r["bucket_start"]).total_seconds() != 60 for r in rows):
            raise ValueError("fixed windows require one-minute OHLCV")
    series = [[r for r in rows if r["price_basis"] == basis
               and (quote is None or r["quote_token_address"] == quote)]
              for basis, quote in (("usd", None), ("native", _SOL))]
    chosen = next((bars for bars in series if bars), [])
    if window_minutes is not None:
        # Prefer a price series with an actual trade in the requested window.
        chosen = next((bars for bars in series if bars and
                       _cutoff_ticks(bars[-1]["bucket_start"], "s") // 60 >= start_minute), chosen)
    if not chosen:
        return pa.Table.from_pylist([{"status": "no_observed_usd_or_sol_bars",
                                     "n_source_bars": 0, "n_drawn_bars": 0,
                                     "window_minutes": window_minutes, "n_empty_markers": 0}], schema=_SCHEMA)
    basis = chosen[0]["price_basis"]
    # The upstream Plotly chart uses bucket timestamps and a volume subplot
    # (reference/meme/environ/data_loader.py:141-185). The current PNG uses
    # price only and draws up to 120 evenly spaced groups of observed bars.
    # This launch-to-decision view compresses inactive intervals to keep the
    # candles legible. A fixed-duration view would reserve each time slot.
    # The OHLCV rows retain the UTC times for measuring actual gaps.
    previous_close = None
    if window_minutes is None:
        step = (len(chosen) + 119) // 120
        groups = [chosen[i:i+step] for i in range(0, len(chosen), step)]
    else:
        step = (window_minutes + 119) // 120
        groups = [[] for _ in range((window_minutes + step - 1) // step)]
        for row in chosen:
            offset = _cutoff_ticks(row["bucket_start"], "s") // 60 - start_minute
            if offset < 0:
                previous_close = row["close"]
            else:
                groups[offset // step].append(row)
        chosen = [row for group in groups for row in group]
    # Scale to visible trades and any carried close actually drawn at the left.
    endpoints = [previous_close] if previous_close is not None and not groups[0] else []
    lo = min(endpoints + [x["low"] for x in chosen])
    hi = max(endpoints + [x["high"] for x in chosen])
    w, h = 724, 320
    pad = 20
    pix = bytearray(bytes((249, 250, 252)) * (w * h))

    def rect(x0, y0, x1, y1, rgb):
        band = bytes(rgb) * (x1 - x0 + 1)
        for y in range(y0, y1 + 1):
            i = (y * w + x0) * 3
            pix[i:i+len(band)] = band

    for i in range(5):
        yy = pad + round((h - 2 * pad) * i / 4)
        rect(pad, yy, w - pad, yy, (220, 225, 234))

    def y(price):
        return h // 2 if hi == lo else h - pad - round((price - lo) / (hi - lo) * (h - 2 * pad))

    stride = (w - 2 * pad) / len(groups)
    half = max(1, min(6, int(stride * 0.3)))
    empty_markers = 0
    for j, group in enumerate(groups):
        x = pad + int((j + 0.5) * stride)
        if not group:
            # Upstream drops empty minutes. In a fixed window a neutral,
            # one-pixel dash carries the last visible close as a reference.
            if previous_close is not None:
                yy = y(previous_close)
                rect(x-half, yy, x+half, yy, (99, 107, 119))
                empty_markers += 1
            continue
        o, c = group[0]["open"], group[-1]["close"]
        previous_close = c
        low, high = min(r["low"] for r in group), max(r["high"] for r in group)
        color = (0, 136, 97) if c >= o else (188, 47, 69)
        if low == high == o == c:
            # MEMEBench display choice: keep a flat candle legible on a gridline
            # with a three-pixel dash centered at the observed price. Table 1
            # leaves styling open and the upstream chart uses Plotly's defaults.
            price_y = y(o)
            rect(x - max(2, half), price_y - 1, x + half, price_y + 1, color)
            continue
        rect(x, y(high), x, y(low), color)
        rect(x-half, min(y(o), y(c)), x+half, max(y(o), y(c)), color)
    scanlines = b"".join(b"\x00" + pix[(j*w*3):((j+1)*w*3)] for j in range(h))
    png = (b"\x89PNG\r\n\x1a\n"
           + _chunk(b"IHDR", struct.pack("!2I5B", w, h, 8, 2, 0, 0, 0))
           + _chunk(b"IDAT", zlib.compress(scanlines))
           + _chunk(b"IEND", b""))
    return pa.Table.from_pylist([{
        "image_url": "data:image/png;base64," + base64.b64encode(png).decode("ascii"),
        "price_basis": basis, "n_source_bars": len(chosen), "n_drawn_bars": sum(bool(g) for g in groups),
        "first_bucket_start": chosen[0]["bucket_start"].isoformat() if chosen else None,
        "last_bucket_start": chosen[-1]["bucket_start"].isoformat() if chosen else None,
        "window_minutes": window_minutes, "minutes_per_display_slot": step if window_minutes else None,
        "n_empty_markers": empty_markers,
        "min_price": lo, "max_price": hi, "status": "available",
    }], schema=_SCHEMA)
