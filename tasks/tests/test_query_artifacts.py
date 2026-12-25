import json
from pathlib import Path
import tempfile
import unittest
from tasks.copy_trading_zeroshot.mcp.query_artifacts import materialize
from tasks._harbor.zeroshot_job import prepare

class QueryArtifacts(unittest.TestCase):
    def test_page_receipt_never_embeds_raw_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); audit=root/'audit.jsonl'
            rows=[{'value': 'x'*10000,'amount':i} for i in range(100)]
            receipt=materialize(root,audit,'token_history',{'limit':100,'offset':0},{'rows':rows,'count':1000,'next_offset':100})
            self.assertEqual((receipt['rows'],receipt['count'],receipt['next_offset']),(100,1000,100))
            self.assertLess(len(json.dumps(receipt)),512)
            actual=root/Path(receipt['path']).name
            self.assertEqual([json.loads(x) for x in actual.read_text().splitlines()],rows)
            self.assertEqual(json.loads(audit.read_text())['bytes'],actual.stat().st_size)
            self.assertNotIn('x'*100,audit.read_text())
    def test_each_agent_mounts_only_own_readonly_page_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)/'tasks'; template=Path(__file__).resolve().parents[1]/'copy_trading_zeroshot'/'harbor'
            prepare(template,target,[1,2],size=2,persistent=True,provider=True,agent_auth=False,query_files=True)
            for i in (1,2):
                p=target/f'case-{i:03d}'
                compose=(p/'environment/docker-compose.yaml').read_text()
                self.assertIn(f'${{MEME_QUERY_ROOT:?}}/case-{i:03d}',compose)
                self.assertIn('target: /query\n        read_only: true',compose)
                self.assertNotIn('MEME_AUTH_FILE',compose)
                self.assertNotIn(f'${{MEME_QUERY_ROOT:?}}/case-{3-i:03d}',compose)
                self.assertIn('/evidence/query-audit.jsonl',(p/'task.toml').read_text())

    def test_actual_cache_usage_missing_is_not_zero(self):
        from tasks._harbor.meter import summarize
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'p.jsonl'
            rows=[{'event':'http','request':'a'}, {'event':'http','request':'b'}, {'event':'http','request':'c'},
                  {'event':'response.completed','request':'a','model':'gpt-6-luna','usage':{'input_tokens':100,'cached_input_tokens':75,'output_tokens':5}},
                  {'event':'response.incomplete','request':'b','model':'gpt-6-luna','usage':{'input_tokens':200,'output_tokens':6}}]
            p.write_text('\n'.join(json.dumps(r) for r in rows))
            report=summarize([p,p])
            self.assertEqual((report['http_requests'],report['terminal_responses'],report['missing_terminal_responses']),(3,2,1))
            self.assertEqual((report['cache_metered_responses'],report['cache_missing_responses'],report['cache_token_hit_rate']),(1,1,.75))

    def test_pending_query_marks_only_unfinished_or_cancelled(self):
        from tasks._harbor.persistent import pending_query_events
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'query-events.jsonl'
            events=[('a','dispatch'),('a','completed'),('b','dispatch'),('c','dispatch'),('c','cancelled'),('d','dispatch'),('d','failed')]
            p.write_text('\n'.join(json.dumps({'request':r,'event':e}) for r,e in events))
            self.assertEqual(pending_query_events(p),{'b','c'})

    def test_harbor_http_has_no_shorter_read_deadline(self):
        from tasks.copy_trading_zeroshot.agent.mcp_client import transport_timeout
        formal=transport_timeout('http://mcp-server:8000/coin/mcp')
        self.assertIsNone(formal.read)
        self.assertEqual(formal.connect,10)
        self.assertEqual(transport_timeout('http://127.0.0.1:8000/mcp').read,120)
