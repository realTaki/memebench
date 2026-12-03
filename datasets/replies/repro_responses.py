"""Reproduce MEMEBench's Responses labels with the realtime Responses endpoint.

Install pyarrow, set OPENAI_API_KEY for your authorized project, then run:
    python repro_responses.py replies.parquet responses.parquet
This makes one paid API call per distinct comment. Input rows and other columns
are copied to a new file. is_bot_comment_response is the returned Boolean.
Sentiment is validated but not exported, and this recipe returns no probability.
If a comment yields no valid label, the script stops without creating an output.
"""

import argparse
import http.client
import json
import os
import tempfile
from pathlib import Path
from uuid import uuid4

HERE = Path(__file__).resolve().parent
MODEL = 'gpt-6-luna'
TAG = 'is_bot_comment_response'


def prefix():
    contract = json.loads((HERE / 'copytrading_prompt.json').read_bytes())
    pad = (HERE / 'paper-cache-padding.txt').read_text(encoding='utf-8')
    messages = [*contract['messages'], {'role': 'developer', 'content': [
        {'type': 'input_text', 'text': pad, 'prompt_cache_breakpoint': {'mode': 'explicit'}}
    ]}]
    return messages, contract['format']


def payload(shared, text):
    messages, output_format = shared
    return {'model': MODEL, 'input': [*messages, {'role': 'user', 'content': text}],
            'text': {'format': output_format}, 'store': False, 'reasoning': {'effort': 'none'},
            'temperature': 0, 'prompt_cache_options': {'mode': 'explicit'},
            'max_output_tokens': 64}


def parse(value):
    if value.get('model') != MODEL or value.get('service_tier', 'default') not in ('default', 'standard'):
        raise ValueError('Unexpected Responses model or service tier')
    if value.get('status') != 'completed' or value.get('error'):
        raise ValueError('Responses did not complete successfully')
    parts = [part for msg in value.get('output', []) if msg.get('type') == 'message'
             and msg.get('role') == 'assistant' for part in msg.get('content', [])]
    if len(parts) != 1 or parts[0].get('type') != 'output_text':
        raise ValueError('Responses did not return exactly one label')
    label = json.loads(parts[0]['text'])
    if (not isinstance(label, dict) or set(label) != {'bot', 'sentiment'}
            or type(label['bot']) is not bool or label['sentiment'] not in ('positive', 'negative')):
        raise ValueError('Invalid Responses label')
    return label['bot']


def post(conn, key, body):
    conn.request('POST', '/v1/responses',
                 json.dumps(body, ensure_ascii=False, separators=(',', ':')).encode(),
                 {'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json',
                  'X-Client-Request-Id': str(uuid4())})
    response = conn.getresponse()
    content = response.read()
    if response.status != 200:
        raise RuntimeError(f'Responses returned HTTP {response.status}')
    return json.loads(content)


def reproduce(source, destination, send):
    import pyarrow as pa
    import pyarrow.parquet as pq

    if destination.exists() or source.resolve() == destination.resolve():
        raise ValueError('Choose a fresh output path')
    table = pq.read_table(source)
    texts = table.column('text').to_pylist()
    if any(not isinstance(x, str) or not x.strip() for x in texts):
        raise ValueError('Expected nonblank strings in the text column')
    shared = prefix()
    labels = {text: parse(send(payload(shared, text))) for text in dict.fromkeys(texts)}
    values = pa.array((labels[text] for text in texts), type=pa.bool_())
    idx = table.schema.get_field_index(TAG)
    table = table.set_column(idx, TAG, values) if idx >= 0 else table.append_column(TAG, values)
    # Retain metadata for unrelated columns, but avoid carrying over stale run receipts.
    metadata = dict(table.schema.metadata or {})
    metadata[b'memebench.comment_bot.response'] = json.dumps(
        {'model': MODEL, 'endpoint': '/v1/responses', 'reasoning': 'none',
         'temperature': 0, 'max_output_tokens': 64, 'cache_mode': 'explicit'}).encode()
    with tempfile.NamedTemporaryFile(dir=destination.parent) as temp:
        pq.write_table(table.replace_schema_metadata(metadata), temp.name)
        os.link(temp.name, destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    key = os.getenv('OPENAI_API_KEY')
    if not key:
        parser.error('Set OPENAI_API_KEY for your own authorized project')
    conn = http.client.HTTPSConnection('api.openai.com', timeout=180)
    try:
        reproduce(args.source, args.destination, lambda body: post(conn, key, body))
    finally:
        conn.close()


if __name__ == '__main__':
    main()
