"""Run one live Wallet/Coin/Timing tool-delivery check against the local dataset.

From the project root, with OPENAI_API_KEY set:
    python -m tasks.copy_trading.smoke_luna
"""
import base64
import json
import os
from pathlib import Path
import struct
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import zlib

from . import coin_agent, timing_agent, wallet_agent
from .benchmark import AgentView, Evaluation

MODEL = "gpt-6-luna"
# USD per million tokens, standard processing. Count all input at the uncached rate.
INPUT_LIMIT, OUTPUT_LIMIT = 30_000, 6_000
ROLES = (
    (timing_agent, "timing_amount_quantity", "Retrieve the first-buy amounts and the training-profile status.",
     "Echo amount_usd, token_quantity, unit_price_usd_context and status exactly as returned."),
    (coin_agent, "token_candlestick_chart", "Retrieve the full-history price and volume chart.",
     "Read the image. Return tallest_volume_quarter as an integer 1 to 4, "
     "counting equal horizontal quarters from left to right in the lower panel."),
    (wallet_agent, "wallet_rolling_returns", "Retrieve the wallet's closed-project return statistics.",
     "Echo closed_token_count as an integer."),
)


def post(path, payload):
    request = Request("https://api.openai.com/v1/responses" + path,
                      data=json.dumps(payload, allow_nan=False).encode(),
                      headers={"Authorization": "Bearer " + os.environ["OPENAI_API_KEY"],
                               "Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=120) as response:
            return json.load(response)
    except HTTPError as exc:
        error = json.load(exc).get("error", {})
        raise RuntimeError(f"OpenAI HTTP {exc.code}: {error.get('code')} {error.get('param')}") from None


class Budget:
    def __init__(self):
        self.inputs = self.outputs = self.cached = 0

    def request(self, context, tool_choice, max_output):
        count = post("/input_tokens", context)["input_tokens"]
        if self.inputs + count + 256 > INPUT_LIMIT or self.outputs + max_output > OUTPUT_LIMIT:
            raise RuntimeError("Next request exceeds the single-sample budget")
        response = post("", {**context, "max_output_tokens": max_output, "store": False,
                             "reasoning": {"effort": "none"}, "tool_choice": tool_choice,
                             "service_tier": "default"})
        usage = response["usage"]
        self.inputs += usage["input_tokens"]
        self.outputs += usage["output_tokens"]
        self.cached += usage["input_tokens_details"]["cached_tokens"]
        print("response", response["id"], response["status"], usage["input_tokens"],
              usage["output_tokens"], flush=True)
        if response["status"] != "completed":
            raise RuntimeError("Incomplete response")
        return response["output"]


def volume_quarters(image_url):
    # The in-repo renderer writes unfiltered RGB scanlines. Locate all tied
    # tallest bars on the first gray volume scanline, independently of the model.
    png = base64.b64decode(image_url.split(",", 1)[1], validate=True)
    width, height = struct.unpack_from(">II", png, 16)
    offset, encoded = 8, bytearray()
    while offset < len(png):
        length, kind = struct.unpack_from(">I4s", png, offset)
        if kind == b"IDAT":
            encoded.extend(png[offset + 8:offset + 8 + length])
        offset += 12 + length
    pixels = zlib.decompress(encoded)
    stride = 1 + 3 * width
    for y in range(320, height - 20):
        line = pixels[y * stride + 1:(y + 1) * stride]
        cols = [x for x in range(20, width - 20)
                if line[3*x:3*x+3] == bytes((110, 118, 130))]
        if cols:
            return {1 + 4 * (x - 20) // (width - 40) for x in cols}
    raise ValueError("Chart has no visible volume bars")


def main():
    evaluation = Evaluation.from_dataset(Path.cwd())
    sample, = evaluation.sample(1, seed=42)
    bound = AgentView(evaluation).for_sample(sample["sample_id"])
    budget = Budget()
    print("sample", sample["sample_id"], flush=True)
    failures = []
    try:
        for module, expected_tool, objective, receipt_instruction in ROLES:
            def adapter(*, system, user, tools):
                definitions = [{"type": "function", "name": name, "description": task,
                                "parameters": {"type": "object", "properties": {},
                                               "additionalProperties": False}, "strict": True}
                               for _, name, task, _ in ROLES if name in tools.names]
                user += ("\nSingle-sample delivery check. " + objective +
                         " Choose one available function. After reading its output, include "
                         "a receipt object alongside reasoning and result in your JSON. " + receipt_instruction)
                history = [{"role": "user", "content": user}]
                context = dict(model=MODEL, input=history, instructions=system, tools=definitions)
                output = budget.request(context, "required", 300)
                calls = [item for item in output if item["type"] == "function_call"]
                if len(calls) != 1 or calls[0]["name"] != expected_tool or json.loads(calls[0]["arguments"]) != {}:
                    raise RuntimeError("Model did not request the expected bound tool once")
                call = calls[0]
                print("dispatch", expected_tool, flush=True)
                row, = tools(call["name"])["rows"]
                row = dict(row)
                content = []
                if expected_tool == "token_candlestick_chart":
                    url = row.pop("image_url")
                    quarters = volume_quarters(url)
                    content.append({"type": "input_image", "image_url": url, "detail": "high"})
                elif expected_tool == "wallet_rolling_returns":
                    # Keep the portfolio summary within the budget on high-activity wallets.
                    row["open_rounds"] = {k: v for k, v in row["open_rounds"].items() if k != "positions"}
                content.insert(0, {"type": "input_text", "text": json.dumps(row, allow_nan=False)})
                history.extend(output)
                history.append({"type": "function_call_output", "call_id": call["call_id"], "output": content})
                final = budget.request(context, "none", 700)
                answer = json.loads("".join(part["text"] for msg in final if msg["type"] == "message"
                                            for part in msg["content"] if part["type"] == "output_text"))
                receipt = answer["receipt"]
                if expected_tool == "token_candlestick_chart":
                    passed = receipt.get("tallest_volume_quarter") in quarters
                    print("pixel reference", sorted(quarters))
                else:
                    keys = ("closed_token_count",) if expected_tool == "wallet_rolling_returns" else (
                        "amount_usd", "unit_price_usd_context", "token_quantity", "status")
                    passed = all(key in receipt and receipt[key] == row[key] for key in keys)
                required = module.OUTPUT_SCHEMA["schema"]["properties"]["reasoning"]["required"]
                passed = passed and type(answer["result"]) is bool and all(
                    isinstance(answer["reasoning"].get(key), str) for key in required)
                print(expected_tool, "PASS" if passed else "FAIL", receipt, flush=True)
                if not passed:
                    failures.append(expected_tool)
                return answer
            module.run(adapter, sample, bound)
    finally:
        cost = ((budget.inputs - budget.cached) * .10 + budget.cached * .01 + budget.outputs * .50) / 1_000_000
        print("usage", budget.inputs, "input,", budget.cached, "cached,", budget.outputs,
              "output; estimated USD from returned usage", f"{cost:.8f}", flush=True)
    if failures:
        raise SystemExit("Failed evidence checks: " + ", ".join(failures))


if __name__ == "__main__":
    main()
