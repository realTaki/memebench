"""Modeling-specific MCP catalog. No ZeroShot specialist prompts or tools."""
from mcp import types
from jsonschema import Draft202012Validator


def schema(properties=None, required=()):
    return {"type":"object","properties":properties or {},"required":list(required),"additionalProperties":False}

TEXT={"type":"string"}
TOOLS={
    "session_status":("Report the current phase, chronological submission count, cutoff and configured budgets.",schema()),
    "history_catalog":("List the pre-cutoff historical data tables and available columns. Available throughout the run.",schema()),
    "history_query":("Read one requested pre-cutoff historical data page as a local read-only Parquet file. Analyze with local tools. Follow next_cursor to continue; no cumulative query limit.",schema({"table":TEXT,"cursor":{"type":["string","null"]},"limit":{"type":"integer","minimum":1},"columns":{"type":"array","items":TEXT},"wallet_address":TEXT,"token_address":TEXT,"start":TEXT,"stop":TEXT},["table"])),
    "seal_fit":("Finish modeling now and start the shared live clock. Your existing local model and files remain available.",schema()),
    "current_signal":("Read only the current chronological signal. No next signal is available until this answer is durable.",schema()),
    "submit_follow":("Commit one strict Boolean answer for the currently issued ordinal. Then request the next current signal.",schema({"ordinal":{"type":"integer","minimum":1},"follow":{"type":"boolean"}},["ordinal","follow"]))}


def inventory():
    return [types.Tool(name=n,description=d,inputSchema=s) for n,(d,s) in TOOLS.items()]


def validate(name,args):
    if name not in TOOLS or not isinstance(args,dict) or not Draft202012Validator(TOOLS[name][1]).is_valid(args):
        raise ValueError("invalid Modeling tool or arguments")
