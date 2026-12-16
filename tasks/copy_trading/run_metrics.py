"""One public-safe row per case, with private traces deliberately excluded."""
from decimal import Decimal
import math
from statistics import mean, median


def count(value):
    return value if type(value) is int and value >= 0 else None


def elapsed(value):
    return (round(value, 6) if type(value) in (int, float)
            and math.isfinite(value) and value >= 0 else None)


def _token_metrics(row):
    raw = row.get("usage")
    u = raw if isinstance(raw, dict) else {}
    num_input = count(u.get("input_tokens"))
    cached = count(u.get("cached_input_tokens"))
    out = count(u.get("output_tokens"))
    thinking = count(u.get("reasoning_tokens"))
    calls = count(u.get("requests"))
    metered = count(u.get("metered_requests"))
    written = count(u.get("cache_write_tokens"))
    w30, w12 = (count(u.get(k)) for k in ("cache_write_30m_tokens","cache_write_12h_tokens"))
    bound = count(u.get("max_input_tokens_per_metered_unit"))
    if bound is not None and (num_input is None or not 0 < bound <= num_input
                              or (calls is not None and calls * bound < num_input)):
        bound = None
    if cached is not None and (num_input is None or cached > num_input):
        cached = None
    uncached = num_input - cached if num_input is not None and cached is not None else None
    if written is not None and (uncached is None or written > uncached):
        written = None
    if w30 is not None and w12 is not None:
        if written is None or w30 + w12 != written:
            w30 = w12 = None
    elif w30 is not None or w12 is not None:
        w30 = w12 = None
    if thinking is not None and (out is None or thinking > out):
        thinking = None
    if "metered_requests" in u:
        coverage = "complete" if calls is not None and calls > 0 and calls == metered else "partial"
    else:
        coverage = "provider_reported" if calls is not None and calls > 0 else "unknown"
    if not (num_input or out):
        coverage = "unknown"
    elif row.get("status") != "answered":
        coverage = "partial"
    if coverage not in ("complete","provider_reported"):
        bound = None
    return {"input": num_input, "cached_input": cached, "uncached_input": uncached,
            "cache_write": written, "cache_write_30m": w30, "cache_write_12h": w12,
            "max_input_per_metered_unit": bound, "output": out, "reasoning_in_output": thinking,
            "metering_coverage": coverage}


def _cost(tokens, rate):
    if rate is None or tokens["metering_coverage"] not in ("complete", "provider_reported"):
        return None, None, None
    keys = ("input", "cached_input", "uncached_input", "output")
    if any(tokens[key] is None for key in keys):
        return None, None, None
    threshold = rate.get("max_input_per_request")
    # Case total <= threshold proves every request was short. A larger
    # case might contain a mix, so bound the total without treating it as one request.
    upper = tokens["max_input_per_metered_unit"] or tokens["input"]
    all_short = threshold is None or upper <= threshold
    unit = lambda key: Decimal(str(rate["per_million"][key]))
    input_base = (tokens["uncached_input"] * unit("uncached_input")
                  + tokens["cached_input"] * unit("cached_input"))
    output = tokens["output"] * unit("output")
    base = input_base + output
    writes = rate["per_million"].get("cache_write")
    # Cache creation is a subset of uncached input. Its rate replaces the
    # ordinary input rate for those tokens rather than being added on top.
    low_write = high_write = 0
    if writes:
        deltas = [Decimal(str(x)) - unit("uncached_input") for x in writes.values()]
        known = tokens["cache_write"]
        if tokens["cache_write_30m"] is not None and tokens["cache_write_12h"] is not None:
            low_write = high_write = sum(
                (Decimal(str(writes[ttl])) - unit("uncached_input")) * wad
                for ttl, wad in (("30m",tokens["cache_write_30m"]),("12h",tokens["cache_write_12h"])))
        else:
            low_write = 0 if known is None else known * min(deltas)
            high_write = (tokens["uncached_input"] if known is None else known) * max(deltas)
    lo = input_base + output + low_write
    m = rate.get("long_context_multiplier") if not all_short else None
    hi = ((input_base + high_write) * Decimal(str(m["input"])) + output * Decimal(str(m["output"]))
          if m else input_base + output + high_write)
    norm = lambda x: round(float(x / 1_000_000), 9)
    return norm(base), norm(lo), norm(hi)


def _distribution(values):
    if not values:
        return {"cases": 0, "mean": None, "median": None, "p90": None}
    values = sorted(values)
    return {"cases": len(values), "mean": round(mean(values), 6),
            "median": round(median(values), 6),
            "p90": values[math.ceil(.9 * len(values)) - 1]}


def build_report(scored, decisions, replay, price_cards):
    """Build protocol-tagged scalar evidence for the exact scored roster."""
    model = scored["system"]["requested_model"]
    provider = scored["system"]["provider"].split(":", 1)[0]
    rate = price_cards.get(f"{provider}/{model}")
    rows = []
    if len(replay) != len(decisions) or len(replay) != scored["metrics"]["scored_cases"]:
        raise ValueError("Result telemetry must match the scored roster.")
    for i, (d, case) in enumerate(zip(decisions, replay), 1):
        assert d["item"] == i
        call_count = count(d.get("mcp_tool_calls"))
        types = count(d.get("mcp_distinct_tools"))
        if call_count is None or types is None or types > call_count:
            call_count = types = None
        tokens = _token_metrics(d)
        base, lo, hi = _cost(tokens, rate)
        rows.append({
            "case": i,
            "status": d["status"],
            "follow": d["follow"] if d["status"] == "answered" else None,
            "executed_follow": d["follow"],
            "elapsed_seconds": elapsed(d.get("elapsed_seconds")),
            "mcp_tool_calls": call_count,
            "mcp_distinct_tools": types,
            "tokens": tokens,
            "api_equivalent_base": base,
            "api_equivalent_low": lo,
            "api_equivalent_high": hi,
            **case,
        })
    measured = [r for r in rows if r["api_equivalent_base"] is not None]
    metered = [r for r in rows if all(r["tokens"][k] is not None for k in ("input","cached_input","output"))
               and r["tokens"]["metering_coverage"] in ("complete", "provider_reported")]
    total = lambda field: round(math.fsum(r[field] for r in measured), 9) if measured else None
    totals = {k:sum(r["tokens"][k] for r in metered) if metered else None
              for k in ("input","cached_input","uncached_input","output")}
    return {
        "schema_version":"memebench.copy_trading.case_metrics.v1",
        "run":{key:scored[key] for key in ("task","dataset","queue","system","code_commit","configuration","protocol")},
        "pricing":rate,
        "definitions":{
            "elapsed":"Local monotonic wall time from starting the case adapter until it returns; no queue or scorer.",
            "tool_calls":"Requests reaching the trusted MCP tools/call handler; includes rejections, excludes listings and native tools.",
            "distinct_tools":"Distinct registered MCP names addressed across all three roles.",
            "api_equivalent":"Reference list rates, not account debit. Base uses short-context input without write premiums; low/high bound unknown writes and long requests. Costs cover selected attempts and their internal calls, not discarded attempts.",
            "replay":"Observed economic replay is zero for no-follow; if_follow is the same counterfactual replay with a first buy of USD 1."
        },
        "summary":{
            "scored_cases": len(rows),
            "answered_cases": sum(r["status"]=="answered" for r in rows),
            "timeout_cases": sum(r["status"]=="timeout" for r in rows),
            "decision_seconds": _distribution([r["elapsed_seconds"] for r in rows
                                                if r["status"]=="answered" and r["elapsed_seconds"] is not None]),
            "timeout_seconds": _distribution([r["elapsed_seconds"] for r in rows
                                               if r["status"]=="timeout" and r["elapsed_seconds"] is not None]),
            "mcp_tool_calls": _distribution([r["mcp_tool_calls"] for r in rows if r["mcp_tool_calls"] is not None]),
            "mcp_distinct_tools": _distribution([r["mcp_distinct_tools"] for r in rows if r["mcp_distinct_tools"] is not None]),
            "token_cases":len(metered),
            "tokens":totals,
            "input_cache_hit_pct":round(100*totals["cached_input"]/totals["input"], 6) if totals["input"] else None,
            "api_cost_cases":len(measured),
            "api_base_per_task":_distribution([r["api_equivalent_base"] for r in measured]),
            "api_cost_currency":rate["currency"] if rate else None,
            "api_cost_base":total("api_equivalent_base"),
            "api_cost_low":total("api_equivalent_low"),
            "api_cost_high":total("api_equivalent_high"),
        },
        "cases":rows,
    }


def cost_per_task_line(d, currency):
    if not d["cases"]:
        return "- API-equivalent cost per task: unavailable."
    return (f"- Base cost per task ({d['cases']} measured): {currency} "
            f"{d['mean']:,.6f} mean, {d['median']:,.6f} median, {d['p90']:,.6f} P90.")


def render_markdown(scored, report):
    """Write the population statistics separately from the one-row-per-case results."""
    meta, s, m = report["run"], report["summary"], scored["metrics"]
    run, q = meta["system"], meta["queue"]

    def value(x, digits=2):
        return "—" if x is None else f"{x:,.{digits}f}"

    def plain(x):
        return str(x).replace("\r", " ").replace("\n", " ").replace("`", "'").replace("<", "&lt;")

    def row(label, d):
        return (f"| {label} | {d['cases']}/{s['scored_cases']} | "
                + " | ".join(value(d[k]) for k in ("mean","median","p90")) + " |")

    datasets = meta["dataset"]
    def release_name(release):
        return f"`{plain(release['ref'])}` V{release['version']}"

    cohort_sources = release_name(datasets)
    if "task" in datasets:
        cohort_sources += f" + {release_name(datasets['task'])}"

    f = ["# Copy trading benchmark report", "",
         f"- Configuration: `{plain(run['harness'])}` · `{plain(run['requested_model'])}` · "
         f"`{plain(run['reasoning_effort'])}` · `{plain(run['auth_mode'])}`.",
         f"- Source: `{plain(meta['code_commit'])}`; configuration: `{plain(meta['configuration']['path'])}`.",
         f"- Cohort: {cohort_sources}; "
         f"seed {q['seed']}; paper only: {str(q['paper_only']).lower()}; "
         f"{s['scored_cases']} scored ({s['answered_cases']} answers, {s['timeout_cases']} timeouts).",
         f"- Replay: {m['followed_cases']}/{m['scored_cases']} followed "
         f"({100*m['followed_cases']/m['scored_cases']:.2f}%); USD {value(m['gross_buy_usd'])} invested; "
         f"USD {value(m['realized_pnl_usd'])} P&L; ROI {value(m['return_pct'])}"
         + ("%" if m['return_pct'] is not None else "") + ".", "",
         "## Decision time and tool use", "",
         "| Metric | Measured cases | Mean | Median | P90 |",
         "| --- | ---: | ---: | ---: | ---: |",
         row("Decision time in seconds (answered only)", s["decision_seconds"]),
         row("Time to timeout in seconds", s["timeout_seconds"]),
         row("MCP calls received", s["mcp_tool_calls"]),
         row("Distinct registered MCP tools", s["mcp_distinct_tools"]), "",
         "P90 uses nearest rank. Unknown values are excluded, not counted as zero. "
         "Timeouts count as no-follow for replay, not as model decisions. "
         "Decision time includes model and tool waits, but excludes queue and scoring. "
         "MCP counts include rejected call requests that reach the trusted handler; "
         "listings, delegations and native tools are excluded.", "",
         "## Tokens and API-equivalent cost", "",
         f"- Token coverage: {s['token_cases']}/{s['scored_cases']} selected attempts. Known partial metering remains in the per-case record and is excluded from quote totals.",
         f"- Input: {value(s['tokens']['input'],0)}; cached: {value(s['tokens']['cached_input'],0)}; "
         f"uncached: {value(s['tokens']['uncached_input'],0)}; output: {value(s['tokens']['output'],0)}; "
         f"cache hit: {value(s['input_cache_hit_pct'])}{'%' if s['input_cache_hit_pct'] is not None else ''}.",
         f"- Cost coverage: {s['api_cost_cases']}/{s['scored_cases']} selected attempts."]
    price = report["pricing"]
    if price:
        cur = price["currency"]
        f.extend([f"- API-equivalent base: {cur} {value(s['api_cost_base'],4)}; "
                  f"reference range: {cur} {value(s['api_cost_low'],4)} to {value(s['api_cost_high'],4)}.",
                  cost_per_task_line(s["api_base_per_task"], cur),
                  f"- [Provider list rates]({price['source']}), checked {price['observed_on']}; "
                  f"{plain(price['tier'])} tier."])
    else:
        f.append("- No pinned rate for this exact provider and model; cost is unavailable.")
    f.extend(["", "The base uses short-context rates without cache-write premiums. "
              "The range allows for those premiums and unknown long requests. "
              "These are list-price estimates for selected attempts, not actual bills or the cost of discarded "
              "attempts and restarts. Reasoning, when reported, is already included in output tokens.", ""])
    return "\n".join(f)
