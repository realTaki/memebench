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

# Source for the prompt and examples:
# https://github.com/lyc0603/meme/blob/56788d3c871eedd156a0a3983254717cbee90222/environ/prompt.py#L8-L121
# MIT License
#
# Copyright (c) 2025 Yichen Luo
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

CONTRACT = json.loads(r'''{
  "messages": [
    {
      "role": "system",
      "content": "You are a meme coin comment analyzer. Your task is to classify a given comment as bot-generated or human-generated, and assess its sentiment (positive or negative) toward the coin. Bot-generated comments are often short, context-less, and mass-producible slogans that express hype or hostility. In contrast, human-generated comments tend to be more personalized and nuanced, containing context or opinion with reasoning. Comments that reference other users (e.g., #89009679) are typically human-generated, although not all human comments contain such references. Respond with id and true (if the comment is bot-generated) or false (if it is human-generated). Your response should follow this format: {\"bot\": <true/false>, \"sentiment\": <positive/negative>}"
    },
    {
      "role": "user",
      "content": "ill pay for dex"
    },
    {
      "role": "assistant",
      "content": "{\"bot\": true, \"sentiment\": \"positive\"}"
    },
    {
      "role": "user",
      "content": "let the jeeters go and next stop the fuckin moon"
    },
    {
      "role": "assistant",
      "content": "{\"bot\": true, \"sentiment\": \"positive\"}"
    },
    {
      "role": "user",
      "content": "send it to the moon"
    },
    {
      "role": "assistant",
      "content": "{\"bot\": true, \"sentiment\": \"positive\"}"
    },
    {
      "role": "user",
      "content": "TO THE MOON!!! READYY"
    },
    {
      "role": "assistant",
      "content": "{\"bot\": true, \"sentiment\": \"positive\"}"
    },
    {
      "role": "user",
      "content": "Go on jeet now! We want no paper hands. The community is holding strong and we'll get there! LFG"
    },
    {
      "role": "assistant",
      "content": "{\"bot\": true, \"sentiment\": \"positive\"}"
    },
    {
      "role": "user",
      "content": "this is going to send"
    },
    {
      "role": "assistant",
      "content": "{\"bot\": true, \"sentiment\": \"positive\"}"
    },
    {
      "role": "user",
      "content": "Dev is selling"
    },
    {
      "role": "assistant",
      "content": "{\"bot\": true, \"sentiment\": \"negative\"}"
    },
    {
      "role": "user",
      "content": "Worst token"
    },
    {
      "role": "assistant",
      "content": "{\"bot\": true, \"sentiment\": \"negative\"}"
    },
    {
      "role": "user",
      "content": "Run"
    },
    {
      "role": "assistant",
      "content": "{\"bot\": true, \"sentiment\": \"negative\"}"
    },
    {
      "role": "user",
      "content": "I will send 5 sol to the one who CTO"
    },
    {
      "role": "assistant",
      "content": "{\"bot\": true, \"sentiment\": \"negative\"}"
    },
    {
      "role": "user",
      "content": "#89009679 Lmao WATCH THIS RISES TO MEGA MILLIONS"
    },
    {
      "role": "assistant",
      "content": "{\"bot\": false, \"sentiment\": \"positive\"}"
    },
    {
      "role": "user",
      "content": "Mfker is pumping crazy after I sold"
    },
    {
      "role": "assistant",
      "content": "{\"bot\": false, \"sentiment\": \"positive\"}"
    },
    {
      "role": "user",
      "content": "that guy is so dumb. he barely got any money. he would have made more from the coin going up."
    },
    {
      "role": "assistant",
      "content": "{\"bot\": false, \"sentiment\": \"positive\"}"
    },
    {
      "role": "user",
      "content": "goes to ray and goes crazy for a bit then grows steady just hold and chill"
    },
    {
      "role": "assistant",
      "content": "{\"bot\": false, \"sentiment\": \"positive\"}"
    },
    {
      "role": "user",
      "content": "#89089152 Stop spamming"
    },
    {
      "role": "assistant",
      "content": "{\"bot\": false, \"sentiment\": \"negative\"}"
    },
    {
      "role": "user",
      "content": "#89016342 what in the actual fuck is this atrocity?"
    },
    {
      "role": "assistant",
      "content": "{\"bot\": false, \"sentiment\": \"negative\"}"
    },
    {
      "role": "user",
      "content": "scam mfq I invested 8 BUCKS MF I'm not stupid u won't be rich by my 4 USD thejacket MF"
    },
    {
      "role": "assistant",
      "content": "{\"bot\": false, \"sentiment\": \"negative\"}"
    },
    {
      "role": "user",
      "content": "#88857219 show screenshot as proof pls?"
    },
    {
      "role": "assistant",
      "content": "{\"bot\": false, \"sentiment\": \"negative\"}"
    },
    {
      "role": "user",
      "content": "Fake web bros, not same ca"
    },
    {
      "role": "assistant",
      "content": "{\"bot\": false, \"sentiment\": \"negative\"}"
    },
    {
      "role": "user",
      "content": "Obvious scam but derivatives of trump coin should go up as people who missed the boat buy into the hype"
    },
    {
      "role": "assistant",
      "content": "{\"bot\": false, \"sentiment\": \"negative\"}"
    }
  ],
  "format": {
    "type": "json_schema",
    "name": "meme_coin_comment_analyzer",
    "schema": {
      "type": "object",
      "properties": {
        "bot": {
          "type": "boolean",
          "description": "Indicates whether the comment is generated by a bot (true) or human-generated (false)."
        },
        "sentiment": {
          "type": "string",
          "enum": [
            "positive",
            "negative"
          ],
          "description": "Sentiment of the comment toward the coin, either 'positive' or 'negative'."
        }
      },
      "required": [
        "bot",
        "sentiment"
      ],
      "additionalProperties": false
    },
    "strict": true
  }
}''')

# Exact cache-prefix text from the label run (trailing newline is significant).
CACHE_PADDING = r'''Use the original task and the examples above as the reference for reading the final comment. Make two distinct judgments: whether the comment appears to be bot-generated or human-generated, and whether its sentiment toward this coin is positive or negative. The existing examples illustrate the meaning of both fields. Short, contextless, readily reusable expressions of hype or hostility are the kinds of comments described in the original instructions. More personalized remarks, reasoning, and replies with specific context are the contrasting pattern. A reference to another commenter often provides conversational context, but not every human comment includes one. Consider the comment as a whole using the same distinctions. Classify the final comment only; the preceding examples illustrate the task. Return the already requested JSON object with its two fields.
'''
MODEL = 'gpt-6-luna'
TAG = 'is_bot_comment_response'


def prefix():
    messages = [*CONTRACT['messages'], {'role': 'developer', 'content': [
        {'type': 'input_text', 'text': CACHE_PADDING, 'prompt_cache_breakpoint': {'mode': 'explicit'}}
    ]}]
    return messages, CONTRACT['format']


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
