"""Paired case-mix uncertainty, clustering repeated observations of a mint."""
from collections import defaultdict
import math
import random
from statistics import quantiles


def paired_summary(mints, control, treatment, replay):
    # Each resampled cluster carries both decisions and their shared economics.
    grouped = defaultdict(list)
    for mint, a, b, case in zip(mints, control, treatment, replay, strict=True):
        cost, pnl = case["if_follow_invested_usd"], case["if_follow_pnl_usd"]
        grouped[mint].append((1, int(b) - int(a), a * cost, b * cost, a * pnl, b * pnl))

    def totals(rows):
        return tuple(map(math.fsum, zip(*rows)))

    clusters = [totals(cases) for cases in grouped.values()]

    def difference(sample):
        n, flips, ca, cb, pa, pb = totals(sample)
        scale = len(mints) / n
        return (100 * flips / n, (cb - ca) * scale, (pb - pa) * scale,
                100 * (pb / cb - pa / ca) if ca and cb else None)

    point = difference(clusters)
    rng = random.Random(42)
    draws = [difference(rng.choices(clusters, k=len(clusters))) for _ in range(10_000)]
    omissions = [difference(clusters[:i] + clusters[i+1:]) for i in range(len(clusters))]
    out = {"unit": "mint", "clusters": len(clusters), "seed": 42, "paired_draws": len(draws)}
    for i, key in enumerate(("follow_rate_pp", "gross_buy_usd", "realized_pnl_usd", "roi_pp")):
        values = [r[i] for r in draws if r[i] is not None]
        ci = None
        if point[i] is not None and len(values) >= 2:
            cuts = quantiles(values, n=40, method="inclusive")
            ci = [cuts[0], cuts[-1]]
        leave = [r[i] for r in omissions if r[i] is not None]
        out[key] = {
            "valid_draws": len(values), "percentile_95": ci,
            "leave_one_valid": len(leave),
            "leave_one_range": [min(leave), max(leave)] if leave else None,
            "leave_one_sign_reversals": (sum(v * point[i] < 0 for v in leave)
                                          if point[i] is not None else None),
        }
    return out
