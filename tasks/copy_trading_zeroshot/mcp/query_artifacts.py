"""Materialize only a requested, already-validated decision-time page.

The evaluator writes each trial's private query directory; the participant sees
only that directory as a read-only bind mount at /query. No full dataset or
previous case is exposed. JSONL is directly readable by Python, SQLite imports,
and dataframe libraries; charts are separate PNG files.
"""
import base64
from hashlib import sha256
import json
from pathlib import Path
from uuid import uuid4

FORMAT = "memebench-query-v1"


def materialize(root, audit, tool, arguments, page):
    rows, images = [], []
    ident = uuid4().hex
    for i, source in enumerate(page["rows"]):
        row = dict(source)
        image = row.pop("image_url", None)
        if image is not None:
            if tool != "token_candlestick_chart" or not isinstance(image, str) or not image.startswith("data:image/png;base64,"):
                raise ValueError("Unexpected chart format")
            data = base64.b64decode(image.split(",", 1)[1], validate=True)
            if not data.startswith(b"\x89PNG\r\n\x1a\n"):
                raise ValueError("Invalid chart")
            name = f"{ident}-{i}.png"
            (root / name).write_bytes(data)
            row["image_path"] = "/query/" + name
            images.append(row["image_path"])
        rows.append(row)
    name = f"{ident}.jsonl"
    data = b"".join((json.dumps(row, ensure_ascii=False, allow_nan=False, default=str)+"\n").encode() for row in rows)
    (root / name).write_bytes(data)
    receipt = {"format": FORMAT, "path": "/query/"+name, "rows": len(rows),
               "count": page["count"], "next_offset": page["next_offset"],
               "columns": sorted({k for row in rows for k in row}), "images": images,
               "bytes": len(data)}
    # Keep counts/hashes and paging arguments, not raw evidence or prompts.
    record={"tool":tool,"arguments":arguments,"rows":len(rows),"count":page["count"],
            "bytes":len(data),"sha256":sha256(data).hexdigest(),"next_offset":page["next_offset"]}
    with audit.open("a") as stream:
        stream.write(json.dumps(record,allow_nan=False)+"\n")
    return receipt
