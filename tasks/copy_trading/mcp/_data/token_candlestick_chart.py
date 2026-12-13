

# Paper §5.1.3 includes a chart at entry. The authors use fixed one-minute bars;
# overview adapts the grid to observed lifetime and retains gaps. Count SOL volume
# once even when the same swap has both SOL and USD price representations.# Paper: Table 1 and §5.1.2 treat the candlestick visible at the first trade
# as an input. Upstream: scripts/mas_batch.py supplies a pre-rendered image.
# MEMEBench: render visible local bars on demand; the output occupies the
# same input slot, not the same historical PNG.

"""Render decision-time candles as an image for multimodal model adapters."""

from datetime import timedelta
import base64
import math
import struct
import zlib

import pyarrow as pa

from ..chart_diagnostics import MAX_CHART_INTERVAL_SECONDS, MAX_CHART_SLOTS, chart_error, mark_chart_error
from ._history import _EPOCH, _cutoff_ticks
from .token_launches import token_launches
from .token_ohlcv import token_ohlcv

_SOL = "So11111111111111111111111111111111111111112"
_SCHEMA = pa.schema([
    ("image_url", pa.string()), ("price_basis", pa.string()), ("n_source_bars", pa.int64()),
    ("n_drawn_bars", pa.int64()), ("first_bucket_start", pa.string()),
    ("last_bucket_start", pa.string()), ("min_price", pa.float64()), ("max_price", pa.float64()),
    ("status", pa.string()), ("window_minutes", pa.int64()),
    ("minutes_per_display_slot", pa.float64()), ("interval_seconds", pa.int64()),
    ("n_time_slots", pa.int64()), ("range_start", pa.string()), ("range_end", pa.string()), ("n_empty_markers", pa.int64()),
    ("n_volume_bars", pa.int64()), ("max_slot_volume_sol", pa.float64()),
])


def _chunk(kind, data):
    return (struct.pack("!I", len(data)) + kind + data
            + struct.pack("!I", zlib.crc32(kind + data)))


# Paper Table 1 specifies a chart at entry. Upstream plot_candle.py:35 requests
# fixed 1-minute bars and data_loader.py:129-185 uses timestamp positions.
# MEMEBench keeps elapsed time, choosing the finest conventional period that
# fits ~60-120 slots for an overview. Thirty seconds is the short-history floor.
_PERIODS = (30, 60, 120, 180, 300, 600, 900, 1800, 3600, 7200, 14400,
            21600, 43200, 86400)


def _overview_period(duration_us, source_seconds=1):
    needed = -(-duration_us // (120 * 1_000_000))
    for seconds in _PERIODS:
        if seconds >= needed and seconds % source_seconds == 0:
            return seconds
    unit = math.lcm(86400, source_seconds)
    return max(1, (needed + unit - 1) // unit) * unit


def _chart_cutoff_ticks(value, unit):
    try:
        return _cutoff_ticks(value, unit)
    except ValueError as exc:
        mark_chart_error(exc, "cutoff")
        raise


def _window_start(before, minutes):
    if type(minutes) is not int or minutes < 1 or before is None:
        raise chart_error("fixed charts require positive window_minutes and a decision cutoff", "parameter_value")
    try:
        return _EPOCH + timedelta(microseconds=_chart_cutoff_ticks(before, "us") - minutes * 60_000_000)
    except OverflowError as exc:
        raise chart_error("chart window exceeds the supported timestamp range", "size") from exc


def _slot_count(duration_us, seconds):
    if type(seconds) is not int or not 1 <= seconds <= MAX_CHART_INTERVAL_SECONDS:
        raise chart_error("interval_seconds must be a positive representable period", "parameter_value")
    count = (duration_us + seconds * 1_000_000 - 1) // (seconds * 1_000_000)
    # Keep every requested slot individually visible at >=5 pixels; reject
    # oversized fixed PNGs before allocation instead of changing the period.
    if count > MAX_CHART_SLOTS:
        raise chart_error(f"chart exceeds {MAX_CHART_SLOTS} time slots; shorten the window or increase interval_seconds", "size")
    return count


def chart_from_history(root, reader, mint, before, *, before_block, window_minutes=None,
                       interval_seconds=None, window_end=None, swaps=None, launches=None,
                       swap_loader=None, launch_loader=None):
    """Aggregate raw visible swaps at the chosen period, including sub-minute views."""
    if window_end is not None:
        if window_minutes is None or _chart_cutoff_ticks(window_end, "ns") > _chart_cutoff_ticks(before, "ns"):
            raise chart_error("window_end requires a fixed window ending at or before the decision",
                              "parameter_dependency" if window_minutes is None else "cutoff")
        before = window_end
        launches = None
    if window_minutes is None:
        if interval_seconds is not None:
            raise chart_error("specify window_minutes to set a fixed candle period", "parameter_dependency")
        if launches is None and launch_loader is not None:
            launches = launch_loader()
        if launches is None:
            launches = token_launches(root, mint, before, before_block=before_block)
        if len(launches) != 1:
            return token_candlestick_chart(pa.table({}))
        start = launches["launch_timestamp"][0].as_py()
        duration_us = _cutoff_ticks(before, "us") - _cutoff_ticks(start, "us")
        period = _overview_period(duration_us)
    else:
        start = _window_start(before, window_minutes)
        period = 60 if interval_seconds is None else interval_seconds
        _slot_count(window_minutes * 60_000_000, period)
    # Defer expensive data access until the complete chart request is validated.
    if swaps is None and swap_loader is not None:
        swaps = swap_loader()
    if window_end is None and launches is None and launch_loader is not None:
        launches = launch_loader()
    if window_end is not None:
        # Narrow cached swaps strictly to < window_end rather than re-reading Parquet.
        if swaps is not None and len(swaps):
            import pyarrow.compute as pc
            from ._history_layout import TIME
            t_type = swaps.schema.field(TIME).type
            ticks = _chart_cutoff_ticks(window_end, t_type.unit)
            swaps = swaps.filter(pc.less(swaps[TIME], pa.scalar(ticks, type=t_type)))
    try:
        bars = token_ohlcv(root, reader, mint, before, before_block=before_block,
                           interval_seconds=period, bucket_origin=start,
                           swaps=swaps, launches=launches)
        return token_candlestick_chart(bars, window_minutes=window_minutes, before=before,
                                       start=start, interval_seconds=period)
    except OverflowError as exc:
        if window_minutes is None:
            raise
        raise chart_error("Fixed chart range or interval is not representable", "size") from exc


def token_candlestick_chart(candles, *, window_minutes=None, before=None, start=None,
                            interval_seconds=None):
    """Render visible OHLCV on an elapsed-time grid; input must already respect the cutoff."""
    rows = sorted((x for x in candles.to_pylist()
                   if all(math.isfinite(x[k]) and x[k] > 0
                          for k in ("open", "high", "low", "close"))),
                  key=lambda x: x["bucket_start"])
    source_seconds = 1
    if rows:
        source_seconds = int((rows[0]["bucket_end"] - rows[0]["bucket_start"]).total_seconds())
        if source_seconds <= 0:
            raise chart_error("OHLCV must have positive whole-second periods", "renderer_invariant")
    end = before if before is not None else (rows[-1]["bucket_end"] if rows else None)
    if window_minutes is not None:
        start = _window_start(before, window_minutes)
    elif start is None and rows:
        start = rows[0]["bucket_start"]
    slots = 0
    period = interval_seconds
    if start is not None and end is not None:
        first = _cutoff_ticks(start, "us")
        stop = _cutoff_ticks(end, "us")
        if stop <= first:
            raise chart_error("chart end must follow chart start", "renderer_invariant")
        if period is None:
            period = source_seconds if window_minutes is not None else _overview_period(stop - first, source_seconds)
        slots = _slot_count(stop - first, period)
        rows = [r for r in rows if _cutoff_ticks(r["bucket_start"], "us") < stop]
    metadata = dict(window_minutes=window_minutes, interval_seconds=period, n_time_slots=slots,
                    minutes_per_display_slot=period / 60 if period else None,
                    range_start=(_EPOCH + timedelta(microseconds=first)).isoformat() if slots else None,
                    range_end=(_EPOCH + timedelta(microseconds=stop)).isoformat() if slots else None)
    series = [[r for r in rows if r["price_basis"] == basis
               and (quote is None or r["quote_token_address"] == quote)]
              for basis, quote in (("usd", None), ("native", _SOL))]
    chosen = next((bars for bars in series if bars and _cutoff_ticks(bars[-1]["bucket_start"], "us") >= first),
                  next((bars for bars in series if bars), []))
    if not chosen:
        return pa.Table.from_pylist([{**metadata, "status": "no_observed_usd_or_sol_bars",
                                     "n_source_bars": 0, "n_drawn_bars": 0,
                                     "n_empty_markers": 0, "n_volume_bars": 0}], schema=_SCHEMA)
    basis = chosen[0]["price_basis"]
    # A fixed request keeps its specified period, even beyond 120 slots.
    # Empty slots consume the same horizontal space as traded slots in both views.
    groups = [[] for _ in range(slots)]
    previous_close = None
    bucket_us = period * 1_000_000

    def slot_index(bar):
        index = (_cutoff_ticks(bar["bucket_start"], "us") - first) // bucket_us
        if _cutoff_ticks(bar["bucket_end"], "us") > first + (index + 1) * bucket_us:
            raise chart_error("input bar crosses a chart boundary; aggregate the original swaps at the requested period", "renderer_invariant")
        return index

    for bar in chosen:
        index = slot_index(bar)
        if index < 0:
            previous_close = bar["close"]
        else:
            groups[index].append(bar)

    # Upstream data_loader.py sums the SOL side of buys and sells for its
    # gray volume panel. Even when price uses USD, count only native SOL
    # quote bars: a swap can appear in both OHLCV series. In either view
    # volume follows the displayed time grid and never carries forward.
    volumes = {}
    for bar in series[1]:
        amount = bar.get("volume_quote")
        if amount is None or _cutoff_ticks(bar["bucket_start"], "us") < first:
            continue
        index = slot_index(bar)
        volumes[index] = volumes.get(index, 0.) + amount
    peak_volume = max(volumes.values(), default=None)
    chosen = [row for group in groups for row in group]
    endpoints = [previous_close] if previous_close is not None and not groups[0] else []
    lo = min(endpoints + [x["low"] for x in chosen])
    hi = max(endpoints + [x["high"] for x in chosen])
    w, price_height, h = max(724, 40 + 5 * slots), 320, 400
    pad = 20
    pix = bytearray(bytes((249, 250, 252)) * (w * h))

    def rect(x0, y0, x1, y1, rgb):
        band = bytes(rgb) * (x1 - x0 + 1)
        for y in range(y0, y1 + 1):
            i = (y * w + x0) * 3
            pix[i:i+len(band)] = band

    for i in range(5):
        yy = pad + round((price_height - 2 * pad) * i / 4)
        rect(pad, yy, w - pad, yy, (220, 225, 234))

    def y(price):
        return price_height // 2 if hi == lo else price_height - pad - round((price - lo) / (hi - lo) * (price_height - 2 * pad))

    stride = (w - 2 * pad) / len(groups)
    half = max(1, min(6, int(stride * 0.3)))
    baseline = h - pad
    rect(pad, baseline, w - pad, baseline, (220, 225, 234))
    empty_markers = 0
    for j, group in enumerate(groups):
        x = pad + int((j + 0.5) * stride)
        volume = volumes.get(j, 0.)
        if volume > 0:
            height = max(1, round(volume / peak_volume * (baseline - price_height)))
            rect(x-half, baseline-height, x+half, baseline-1, (110, 118, 130))
        if not group:
            # Upstream drops empty minutes. In either chart view a neutral,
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
        **metadata,
        "n_empty_markers": empty_markers,
        "n_volume_bars": sum(amount > 0 for amount in volumes.values()),
        "max_slot_volume_sol": peak_volume,
        "min_price": lo, "max_price": hi, "status": "available",
    }], schema=_SCHEMA)
