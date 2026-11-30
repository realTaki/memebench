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

_SOL = "So11111111111111111111111111111111111111112"
_SCHEMA = pa.schema([
    ("image_url", pa.string()), ("price_basis", pa.string()), ("n_source_bars", pa.int64()),
    ("n_drawn_bars", pa.int64()), ("first_bucket_start", pa.string()),
    ("last_bucket_start", pa.string()), ("min_price", pa.float64()), ("max_price", pa.float64()),
    ("status", pa.string()),
])


def _chunk(kind, data):
    return (struct.pack("!I", len(data)) + kind + data
            + struct.pack("!I", zlib.crc32(kind + data)))


def token_candlestick_chart(candles):
    """Use one price series; coalesce neighboring bars when the image is dense.

    Input is the decision-time token_ohlcv table. Metadata reports the scale
    and ranges; only observed bars are plotted, with equal spacing per bar.
    """
    rows = sorted((x for x in candles.to_pylist()
                   if all(math.isfinite(x[k]) and x[k] > 0
                          for k in ("open", "high", "low", "close"))),
                  key=lambda x: x["bucket_start"])
    for basis, quote in (("usd", None), ("native", _SOL)):
        chosen = [r for r in rows if r["price_basis"] == basis
                  and (quote is None or r["quote_token_address"] == quote)]
        if chosen:
            break
    if not chosen:
        return pa.Table.from_pylist([{"status": "no_observed_usd_or_sol_bars",
                                     "n_source_bars": 0, "n_drawn_bars": 0}], schema=_SCHEMA)
    # The upstream Plotly chart uses bucket timestamps and a volume subplot
    # (reference/meme/environ/data_loader.py:141-185). The current PNG uses
    # price only and draws up to 120 evenly spaced groups of observed bars.
    # This launch-to-decision view compresses inactive intervals to keep the
    # candles legible. A fixed-duration view would reserve each time slot.
    # The OHLCV rows retain the UTC times for measuring actual gaps.
    step = (len(chosen) + 119) // 120
    groups = [chosen[i:i+step] for i in range(0, len(chosen), step)]
    lo = min(x["low"] for x in chosen)
    hi = max(x["high"] for x in chosen)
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
    for j, group in enumerate(groups):
        o, c = group[0]["open"], group[-1]["close"]
        low, high = min(r["low"] for r in group), max(r["high"] for r in group)
        x = pad + int((j + 0.5) * stride)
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
        "price_basis": basis, "n_source_bars": len(chosen), "n_drawn_bars": len(groups),
        "first_bucket_start": chosen[0]["bucket_start"].isoformat(),
        "last_bucket_start": chosen[-1]["bucket_start"].isoformat(),
        "min_price": lo, "max_price": hi, "status": "available",
    }], schema=_SCHEMA)
