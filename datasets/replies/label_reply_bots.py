"""Offline reply labeling: prepare → export → import → materialize. No network or credentials."""
import argparse
import hashlib
import json
import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
SOURCE = HERE / 'replies.parquet'
PROMPT = HERE / 'copytrading_prompt.json'
# lyc0603/meme@56788d3c871eedd156a0a3983254717cbee90222:environ/prompt.py
PROMPT_DIGEST = '9bee210397b3986c5eaeaa69eccd233bb268aa39b2749302e48f09f6dd6898f3'
BUNDLED_DIGEST = '0aee511700dab85fa0743e34673b094e6c81c267165fb468cbe623663f90e210'
FIELD = 'is_bot_comment'


def digest_file(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def compact(x):
    return json.dumps(x, ensure_ascii=False, separators=(',', ':'))


def validate_contract(c):
    if not isinstance(c, dict) or set(c) != {'messages', 'format'}:
        raise ValueError('prompt contract requires messages and format')
    messages, fmt = c['messages'], c['format']
    if (not isinstance(messages, list) or not messages or
        any(not isinstance(m, dict) or set(m) != {'role', 'content'} or
            m['role'] not in ('system', 'developer', 'user', 'assistant') or
            not isinstance(m['content'], str) or not m['content'].strip() for m in messages)):
        raise ValueError('expected a nonempty list of {role, content} string messages')
    if not isinstance(fmt, dict) or fmt.get('type') != 'json_schema':
        raise ValueError('expected a Responses JSON schema format')
    properties = fmt.get('schema', {}).get('properties', {})
    if (set(properties) != {'bot', 'sentiment'} or
        properties['bot'].get('type') != 'boolean' or
        set(properties['sentiment'].get('enum', ())) != {'positive','negative'}):
        raise ValueError('keep bot Boolean and sentiment positive/negative')
    return messages,fmt


def prompt(contract=None):
    if contract is None:
        raw = PROMPT.read_bytes()
        if hashlib.sha256(raw).hexdigest() != BUNDLED_DIGEST:
            raise ValueError('bundled upstream prompt was changed; use --prompt-contract with a copy')
        contract = json.loads(raw)
    return validate_contract(contract)


def source(path):
    pf = pq.ParquetFile(path)
    if 'text' not in pf.schema_arrow.names:
        raise ValueError('expected replies table with text')
    if FIELD in pf.schema_arrow.names and not pa.types.is_boolean(pf.schema_arrow.field(FIELD).type):
        raise ValueError('expected a Boolean existing ' + FIELD)
    return pf


def stats(db):
    n, labeled, positive = db.execute(
        'SELECT count(*),count(bot),coalesce(sum(bot),0) FROM labels').fetchone()
    return dict(unique_texts=n, labeled_texts=labeled, positive_texts=positive, pending=n-labeled)


def prepare(args):
    source_path = args.source.resolve()
    pf = source(source_path)
    before = digest_file(source_path)
    contract = json.loads(args.prompt_contract.read_text()) if args.prompt_contract else None
    prompt(contract)
    if args.state.exists():
        raise ValueError('state already exists; use status, export, or import to resume')
    cfg = dict(version=1, source_sha256=before, model=args.model,
               reasoning=args.reasoning, prompt_sha256=PROMPT_DIGEST)
    if contract is not None:
        cfg.update(prompt_contract=contract,
                   prompt_sha256=hashlib.sha256(compact(contract).encode()).hexdigest())
    if args.paper_cache_padding is not None:
        if args.model != 'gpt-6-luna' or args.reasoning != 'none':
            raise ValueError('paper-cache mode requires Luna at effort none')
        pad = args.paper_cache_padding.read_text()
        if not pad.strip():
            raise ValueError('paper-cache padding is empty')
        cfg.update(temperature=0, cache_mode='explicit', paper_cache_padding=pad,
                   paper_cache_padding_sha256=hashlib.sha256(pad.encode()).hexdigest())
    salt = compact(cfg).encode() + b'\0'
    if args.state.suffix == '.parquet':
        raise ValueError('choose a dedicated .sqlite state file')
    with tempfile.TemporaryDirectory(dir=args.state.parent) as d:
        path = Path(d) / 'state'
        with closing(sqlite3.connect(path)) as db, db:
            db.execute('CREATE TABLE config (data TEXT NOT NULL)')
            db.execute('CREATE TABLE labels (id TEXT PRIMARY KEY, text TEXT UNIQUE NOT NULL, '
                       'bot INTEGER CHECK(bot IN (0,1)), sentiment TEXT)')
            for batch in pf.iter_batches(columns=['text'], batch_size=8192):
                texts = set(batch.column(0).to_pylist())
                if any(not isinstance(t, str) or not t.strip() for t in texts):
                    raise ValueError('missing/blank text; curate the source rather than assigning false')
                # Only exact Unicode string equality is shared across replies.
                db.executemany('INSERT INTO labels(id,text) VALUES(?,?) ON CONFLICT(text) DO NOTHING',
                               ((hashlib.sha256(salt + t.encode()).hexdigest(), t) for t in sorted(texts)))
            if digest_file(source_path) != before:
                raise ValueError('source changed while reading')
            cfg['rows'] = pf.metadata.num_rows
            db.execute('INSERT INTO config VALUES(?)', [compact(cfg)])
            result = stats(db)
        os.link(path, args.state)  # atomic publish, never overwrite
    return dict(rows=cfg['rows'], **result)


def export(db, cfg, args):
    if args.output.exists() or not (1 <= args.max_rows <= 50_000) or not (1 <= args.max_mb <= 200):
        raise ValueError('use a fresh output directory, 1–50,000 rows and 1–200 decimal MB per shard')
    if args.limit is not None and args.limit <= 0:
        raise ValueError('limit must be positive')
    db.execute('CREATE TABLE IF NOT EXISTS active_wave (path TEXT PRIMARY KEY, requests INTEGER NOT NULL)')
    db.execute('BEGIN IMMEDIATE')
    live = db.execute('SELECT path FROM active_wave').fetchone()
    if live is not None:
        raise ValueError(f'wave still reserved: {live[0]}; import completed results and release the wave first')
    available = args.available_queue_tokens
    estimated = args.estimated_input_tokens_per_request
    if (available is None) != (estimated is None):
        raise ValueError('queue availability and per-request estimate must be provided together')
    limit = args.limit
    if available is not None:
        if available <= 0 or estimated <= 0 or not 0 <= args.queue_reserve_percent < 100:
            raise ValueError('use positive queue and per-request tokens, and a reserve of 0–99%')
        budget = available * (100 - args.queue_reserve_percent) // 100
        wave_requests = budget // estimated
        if wave_requests < 1:
            raise ValueError('no request fits within the available Batch queue budget')
        limit = min(limit, wave_requests) if limit is not None else wave_requests
    contract = cfg.get('prompt_contract')
    if contract is not None and hashlib.sha256(compact(contract).encode()).hexdigest() != cfg['prompt_sha256']:
        raise ValueError('custom prompt hash mismatch')
    messages, fmt = prompt(contract)
    if cfg.get('cache_mode') == 'explicit':
        pad = cfg['paper_cache_padding']
        if hashlib.sha256(pad.encode()).hexdigest() != cfg['paper_cache_padding_sha256']:
            raise ValueError('cache expansion hash mismatch')
        messages.append(dict(role='developer', content=[dict(type='input_text', text=pad,
                                                              prompt_cache_breakpoint={'mode':'explicit'})]))
    n = parts = size = rows = 0
    with tempfile.TemporaryDirectory(dir=args.output.parent) as tmp:
        stage = Path(tmp) / 'export'
        stage.mkdir()
        f = None
        try:
            for key, txt in db.execute('SELECT id,text FROM labels WHERE bot IS NULL ORDER BY rowid LIMIT ?',
                                        [limit if limit else -1]):
                body = dict(model=cfg['model'], input=[*messages, {'role': 'user', 'content': txt}],
                            text={'format': fmt}, store=False)
                if cfg['reasoning']:
                    body['reasoning'] = {'effort': cfg['reasoning']}
                if cfg.get('cache_mode') == 'explicit':
                    body.update(temperature=0, prompt_cache_options={'mode':'explicit'}, max_output_tokens=64)
                line = (compact(dict(custom_id=key, method='POST', url='/v1/responses', body=body))+'\n').encode()
                if len(line) > args.max_mb * 1_000_000:
                    raise ValueError('single request exceeds shard byte limit')
                if f is None or rows == args.max_rows or size + len(line) > args.max_mb * 1_000_000:
                    if f:
                        f.close()
                    parts += 1
                    rows = size = 0
                    f = (stage / f'part-{parts:04d}.jsonl').open('wb')
                f.write(line)
                n += 1
                rows += 1
                size += len(line)
        finally:
            if f:
                f.close()
        result = dict(requests=n, shards=parts)
        if available is not None:
            if n:
                db.execute('INSERT INTO active_wave VALUES (?,?)', (str(args.output.resolve()), n))
            result.update(available_queue_tokens=available, reserved_percent=args.queue_reserve_percent,
                          estimated_queued_tokens=n*estimated, budgeted_queue_tokens=budget)
        os.rename(stage, args.output)
    db.commit()
    return result


def release_wave(db, path):
    with db:
        db.execute('BEGIN IMMEDIATE')
        record = db.execute('SELECT path,requests FROM active_wave').fetchone()
        if record is None or record[0] != str(path.resolve()):
            raise ValueError('this export is not the active queue reservation')
        db.execute('DELETE FROM active_wave WHERE path=?', [record[0]])
    return dict(released_path=record[0], exported_requests=record[1], **stats(db))



def ingest(db, files):
    success = failed = 0
    for path in files:
        with path.open() as f, db:
            for lineno, line in enumerate(f, 1):
                item = json.loads(line)
                key = item['custom_id']
                existing = db.execute('SELECT bot,sentiment FROM labels WHERE id=?', [key]).fetchone()
                if existing is None:
                    raise ValueError(f'{path}:{lineno}: unknown custom_id / other run')
                response = item.get('response') or {}
                body = response.get('body') or {}
                if (item.get('error') or response.get('status_code') != 200
                        or body.get('status') != 'completed' or body.get('error')):
                    failed += 1
                    continue
                outputs = [part for msg in body.get('output', []) if msg.get('type') == 'message'
                           and msg.get('role') == 'assistant' for part in msg.get('content', [])]
                if len(outputs) != 1 or outputs[0].get('type') != 'output_text':
                    failed += 1
                    continue
                try:
                    label = json.loads(outputs[0]['text'])
                    if not isinstance(label, dict) or set(label) != {'bot', 'sentiment'} or type(label['bot']) is not bool or label['sentiment'] not in ('positive', 'negative'):
                        raise ValueError()
                except (KeyError, TypeError, ValueError):
                    failed += 1
                    continue
                value = (int(label['bot']), label['sentiment'])
                if existing[0] is not None and tuple(existing) != value:
                    raise ValueError(f'{path}:{lineno}: conflicting successful result')
                db.execute('UPDATE labels SET bot=?,sentiment=? WHERE id=?', (*value, key))
                success += 1
    return dict(successful_records=success, unsuccessful_records=failed, **stats(db))


def materialize(db, cfg, args):
    pf = source(args.source)
    if args.output.exists() or args.output.resolve() == args.source.resolve():
        raise ValueError('give a fresh output path distinct from the original')
    if digest_file(args.source) != cfg['source_sha256']:
        raise ValueError('source file differs from the one prepared')
    info = stats(db)
    if info['pending'] and not args.allow_partial:
        raise ValueError(f"{info['pending']} distinct texts still pending; full release requires all")
    # Bounded for this corpus (<1M distinct short texts); stream the original wider rows.
    labels = {text: bool(bot) for text, bot in db.execute('SELECT text,bot FROM labels WHERE bot IS NOT NULL')}
    meta = dict(pf.schema_arrow.metadata or {})
    meta[b'memebench.comment_bot'] = compact({**cfg, **info}).encode()
    base_schema = pf.schema_arrow
    existing = base_schema.get_field_index(FIELD)
    if existing >= 0:
        base_schema = base_schema.remove(existing)
    schema = base_schema.append(pa.field(FIELD, pa.bool_())).with_metadata(meta)
    seen = unknown = positives = 0
    with tempfile.TemporaryDirectory(dir=args.output.parent) as d:
        stage = Path(d) / 'replies.parquet'
        with pq.ParquetWriter(stage, schema, compression='zstd') as w:
            for group in range(pf.num_row_groups):
                table = pf.read_row_group(group)
                if existing >= 0:
                    table = table.drop([FIELD])
                values = [labels.get(text) for text in table['text'].to_pylist()]
                seen += len(values)
                unknown += values.count(None)
                positives += values.count(True)
                w.write_table(table.append_column(FIELD, pa.array(values, type=pa.bool_())).replace_schema_metadata(meta))
        if seen != cfg['rows'] or (not args.allow_partial and unknown) or pq.ParquetFile(stage).metadata.num_rows != seen or digest_file(args.source) != cfg['source_sha256']:
            raise ValueError('materialization validation failed')
        os.link(stage, args.output)
    return dict(rows=seen, bot_rows=positives, unknown_rows=unknown, complete=(unknown == 0))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--state', type=Path, required=True, help='private SQLite checkpoint, separate from released dataset')
    sub = parser.add_subparsers(required=True, dest='cmd')
    p = sub.add_parser('prepare')
    p.add_argument('--source', type=Path, default=SOURCE)
    p.add_argument('--model', required=True)
    p.add_argument('--reasoning', choices=('none', 'minimal', 'low', 'medium', 'high'))
    p.add_argument('--prompt-contract', type=Path, help='custom JSON copy of the bundled contract; receives distinct provenance')
    p.add_argument('--paper-cache-padding', type=Path, help='freeze the exact paper-restatement text and use explicit cache and temperature zero')
    p = sub.add_parser('export')
    p.add_argument('output', type=Path)
    p.add_argument('--limit', type=int, help='pilot: export only first N pending distinct texts')
    p.add_argument('--max-rows', type=int, default=50000)
    p.add_argument('--max-mb', type=int, default=190)
    p.add_argument('--available-queue-tokens', type=int, help='model queue headroom, not the tier maximum if other jobs are pending')
    p.add_argument('--estimated-input-tokens-per-request', type=int, help='conservative input estimate from the exact request variant, including cache reads')
    p.add_argument('--queue-reserve-percent', type=int, default=10)
    p = sub.add_parser('release-wave')
    p.add_argument('output', type=Path)
    p.add_argument('--all-terminal-or-unsubmitted', action='store_true', required=True,
                   help='affirm that every submitted shard is terminal and usable results have been imported')
    p = sub.add_parser('import')
    p.add_argument('files', type=Path, nargs='+')
    p = sub.add_parser('materialize')
    p.add_argument('output', type=Path)
    p.add_argument('--source', type=Path, default=SOURCE)
    p.add_argument('--allow-partial', action='store_true', help='for inspection only; missing labels are null')
    sub.add_parser('status')
    args = parser.parse_args()
    if args.cmd == 'prepare':
        result = prepare(args)
    else:
        if not args.state.is_file():
            parser.error('missing checkpoint; run prepare first')
        with closing(sqlite3.connect(args.state)) as db:
            cfg = json.loads(db.execute('SELECT data FROM config').fetchone()[0])
            if args.cmd == 'status':
                result = {**cfg, **stats(db)}
            elif args.cmd == 'export':
                result = export(db, cfg, args)
            elif args.cmd == 'release-wave':
                result = release_wave(db, args.output)
            elif args.cmd == 'import':
                result = ingest(db, args.files)
            else:
                result = materialize(db, cfg, args)
    print(compact(result))


if __name__ == '__main__':
    main()
