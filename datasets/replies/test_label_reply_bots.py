"""Offline CLI acceptance; no network or permanent data changes."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import pyarrow as pa
import pyarrow.parquet as pq

CLI = Path(__file__).with_name('label_reply_bots.py')


class OfflinePipeline(unittest.TestCase):
    def test_complete_and_partial(self):
        with tempfile.TemporaryDirectory() as temp:
            t = Path(temp)
            src = t / 'source.parquet'
            raw = pa.table({'reply_id': [5, 3, 2, 1], 'text': ['A', 'a', 'A', ' A'],
                            'token_address': ['X', 'X', 'X', 'X'],
                            'reply_timestamp': pa.array([1000, 2000, 3000, 4000], type=pa.timestamp('ms', tz='UTC'))})
            pq.write_table(raw, src, row_group_size=2)

            def cli(*args, ok=True):
                result = subprocess.run([sys.executable, CLI, '--state', t / 'state.sqlite', *args],
                                        capture_output=True, text=True)
                if ok:
                    self.assertEqual(result.returncode, 0, result.stderr)
                    return json.loads(result.stdout)
                self.assertNotEqual(result.returncode, 0)

            def output(request, bot):
                content = {'bot': bot, 'sentiment': 'negative'}
                return {'custom_id': request['custom_id'], 'response': {'status_code': 200, 'body': {
                    'status': 'completed', 'output': [{'type': 'message', 'role': 'assistant', 'content': [
                        {'type': 'output_text', 'text': json.dumps(content)}]}]}}}

            def put(items):
                path = t / 'out.jsonl'
                path.write_text(''.join(json.dumps(i) + '\n' for i in items))
                return path

            self.assertEqual(cli('prepare', '--source', src, '--model', 'fixture', '--reasoning', 'none')['unique_texts'], 3)
            self.assertEqual(cli('export', t / 'export', '--max-rows', '1')['shards'], 3)
            self.assertEqual(cli('export', t / 'too_small', '--available-queue-tokens', '900',
                                 '--estimated-input-tokens-per-request', '1000', ok=False), None)
            wave = cli('export', t / 'wave1', '--available-queue-tokens', '2500',
                       '--estimated-input-tokens-per-request', '1000')
            self.assertEqual((wave['requests'], wave['estimated_queued_tokens']), (2, 2000))
            cli('export', t / 'duplicate', ok=False)
            cli('release-wave', t / 'other', '--all-terminal-or-unsubmitted', ok=False)
            cli('release-wave', t / 'wave1', ok=False)
            self.assertEqual(cli('release-wave', t / 'wave1', '--all-terminal-or-unsubmitted')['pending'], 3)
            requests = {d['body']['input'][-1]['content']: d
                        for file in (t / 'export').glob('*.jsonl') for d in [json.loads(file.read_text())]}
            self.assertEqual(len(requests['A']['body']['input']), 42)
            self.assertEqual(requests['A']['body']['reasoning'], {'effort': 'none'})
            failed = dict(custom_id=requests['a']['custom_id'], response={'status_code': 429})
            self.assertEqual(cli('import', put([output(requests['A'], True), failed]))['pending'], 2)
            cli('materialize', t / 'full.parquet', '--source', src, ok=False)
            self.assertFalse((t / 'full.parquet').exists())
            self.assertEqual(cli('materialize', t / 'partial.parquet', '--source', src, '--allow-partial')['unknown_rows'], 2)
            self.assertEqual(pq.read_table(t / 'partial.parquet')['is_bot_comment'].to_pylist(), [True, None, True, None])
            self.assertEqual(cli('export', t / 'retry')['requests'], 2)
            cli('import', put([output(requests['A'], False)]), ok=False)
            cli('import', put([dict(custom_id='unknown', error='failed')]), ok=False)
            self.assertEqual(cli('import', put([output(requests['a'], False), output(requests[' A'], True),
                                                output(requests['A'], True)]))['pending'], 0)
            self.assertTrue(cli('materialize', t / 'full.parquet', '--source', src)['complete'])
            final = pq.read_table(t / 'full.parquet')
            self.assertTrue(raw.equals(final.select(raw.column_names)))
            self.assertEqual(final['is_bot_comment'].to_pylist(), [True, False, True, True])
            self.assertEqual(final.schema.field('is_bot_comment').type, pa.bool_())
            # A repeated text is labeled once but both reply rows count.
            project = t / 'snapshot'
            directory = project / 'datasets' / 'replies'
            directory.mkdir(parents=True)
            (t / 'full.parquet').rename(directory / 'replies.parquet')
            repo = CLI.resolve().parents[2]
            if (repo / 'tools' / 'token_comment_bot.py').is_file():
                sys.path.insert(0, str(repo))
                self.addCleanup(sys.path.remove, str(repo))
                from tools import token_comment_bot
                at = token_comment_bot(project, 'X', '1970-01-01T00:00:04Z').to_pylist()[0]
                after = token_comment_bot(project, 'X', '1970-01-01T00:00:04.001Z').to_pylist()[0]
                self.assertEqual((at['bot_comment_count'], at['matched']), (2, False))
                self.assertEqual((after['bot_comment_count'], after['matched']), (3, True))
            cli('materialize', src, '--source', src, ok=False)
            self.assertTrue(raw.equals(pq.read_table(src)))


if __name__ == '__main__':
    unittest.main()
