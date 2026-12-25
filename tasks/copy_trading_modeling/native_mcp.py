"""Modeling-specific MCP catalog. No ZeroShot specialist prompts or tools."""
from mcp import types
from jsonschema import Draft202012Validator
from tasks.copy_trading_zeroshot.mcp.schema import tool_specs


def schema(properties=None, required=()):
    return {"type":"object","properties":properties or {},"required":list(required),"additionalProperties":False}

TEXT={"type":"string"}
TOOLS={
    "session_status":("Report the current phase, chronological submission count, fit cutoff, current history boundary and configured budgets.",schema()),
    "history_catalog":("List the historical data tables, available columns and current as-of boundary. Available throughout the run.",schema()),
    "history_query":("Read one requested historical data page before the current as-of boundary as a local read-only Parquet file. During fit that boundary is the fit cutoff; each issued live signal advances it to the signal time/block. By default return newest first (order=desc); order=asc returns oldest first. rows is the page size, count is the exact matching as-of total, and page_min_timestamp/page_max_timestamp describe the actual page. Follow next_cursor only for the same query and current history boundary; after a new signal, start a fresh query. Analyze files locally.",schema({"table":TEXT,"cursor":{"type":["string","null"]},"limit":{"type":"integer","minimum":1},"order":{"type":"string","enum":["asc","desc"],"default":"desc"},"columns":{"type":"array","items":TEXT},"wallet_address":TEXT,"token_address":TEXT,"start":TEXT,"stop":TEXT},["table"])),
    "seal_fit":("Finish modeling now and start the shared live clock. Your existing local model and files remain available.",schema()),
    "current_signal":("Read the current chronological signal (including token address, available initial launch metadata, name and symbol; unknown fields are null) and advance available history to its time/block. The next signal arrives after this answer is durable.",schema()),
    "submit_follow":("Commit one strict Boolean answer for the currently issued ordinal. Then request the next current signal.",schema({"ordinal":{"type":"integer","minimum":1},"follow":{"type":"boolean"}},["ordinal","follow"]))}


# Ordinary market API statistics share the exact ZeroShot point-in-time implementation.
for spec in tool_specs(("token_market_summary", "token_ohlcv")):
    desc = spec["description"]
    if spec["name"] == "token_ohlcv":
        desc += " The requested candle page is saved under /query as a read-only JSONL file."
    TOOLS[spec["name"]] = (desc, spec["input_schema"])

def inventory():
    return [types.Tool(name=n,description=d,inputSchema=s) for n,(d,s) in TOOLS.items()]


def validate(name,args):
    if name not in TOOLS or not isinstance(args,dict) or not Draft202012Validator(TOOLS[name][1]).is_valid(args):
        raise ValueError("invalid Modeling tool or arguments")
