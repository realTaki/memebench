"""Exercise production aggregate validation against three invented Parquet rows."""
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

try:
    import pyarrow as pa
    import pyarrow.parquet as pq
except ImportError:
    pa = None


@unittest.skipIf(pa is None, "Use the installed Harbor Python for this no-model replay test")
class ReplayIntegrationTest(unittest.TestCase):
    def test_existing_evaluate_scores_complete_nondefault_cohort(self):
        from tasks.copy_trading_zeroshot.benchmark import Evaluation
        from tasks.copy_trading_zeroshot.queue import task_queue
        from tasks.copy_trading_zeroshot.score_run import evaluate, ScoreError
        root = Path(__file__).resolve().parents[2]
        config = "benchmarks/copy_trading_zeroshot/oracle+scripted/config.json"
        commit = subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip()
        with TemporaryDirectory() as directory:
            data = Path(directory)
            (data/"trading").mkdir()
            examples = data/"examples"
            examples.mkdir()
            schema=pa.schema([
                ("sample_id",pa.binary(16)), ("token_address",pa.string()), ("wallet_address",pa.string()),
                ("first_buy_timestamp",pa.timestamp("us",tz="UTC")), ("first_buy_block_id",pa.int64()),
                ("first_trade",pa.struct([("amount_usd",pa.float64())])),
                ("wallet_prior_tokens",pa.uint32()), ("is_paper_sample",pa.bool_()),
                ("profitable",pa.bool_()), ("outcome",pa.string()), ("gross_buy_cost_usd",pa.float64()),
                ("gross_sell_proceeds_usd",pa.float64()), ("net_swap_cashflow_usd",pa.float64()),
                ("replay_status",pa.string())])
            rows=[{"sample_id":i.to_bytes(16,"big"),"token_address":"synthetic-token",
                   "wallet_address":"synthetic-wallet","first_buy_timestamp":datetime(2024,1,1,tzinfo=timezone.utc),
                   "first_buy_block_id":i,"first_trade":{"amount_usd":1.},"wallet_prior_tokens":16,
                   "is_paper_sample":True,"profitable":True,"outcome":"win",
                   "gross_buy_cost_usd":1.,"gross_sell_proceeds_usd":float(i+1),
                   "net_swap_cashflow_usd":float(i),"replay_status":"reconciled"} for i in (1,2,3)]
            pq.write_table(pa.Table.from_pylist(rows,schema=schema),examples/"examples.parquet")
            queue=task_queue(Evaluation.from_dataset(data,task_dataset=examples),seed=73,count=3,paper_only=True)
            # Test-only schema placeholders below are never emitted or treated as provider evidence.
            metadata={"schema_version":"memebench.copy_trading.contribution.v1","task":"copy_trading",
                       "code_commit":commit,"dataset":{"ref":"fixture/data","version":1,
                       "task":{"ref":"fixture/examples","version":1}},
                       "queue":{"seed":73,"count":3,"paper_only":True},
                       "system":{"provider":"fixture","requested_model":"oracle","returned_model":None,
                       "server_revision":None,"harness":"oracle","harness_version":"fixture",
                       "reasoning_effort":"none","auth_mode":"api_key"},
                       "configuration":{"path":config,"sha256":sha256((root/config).read_bytes()).hexdigest()},
                       "protocol":{"prediction":"follow-bool-v1","scoring":"wallet-coin-replay-gross-buy-v1",
                       "web_search":False,"point_in_time_tools":True}}
            ledger=[{"item":i,"sample_id":q["sample_id"],"follow":i==1,
                     "release":None,"status":"timeout" if i==3 else "answered"} for i,q in enumerate(queue,1)]
            result,_=evaluate(data,ledger,metadata,task_dataset=examples)
            self.assertEqual(result["metrics"]["scored_cases"],3)
            self.assertEqual(result["metrics"]["realized_pnl_usd"],int(queue[0]["sample_id"],16))
            with self.assertRaises(ScoreError):evaluate(data,ledger[:-1],metadata,task_dataset=examples)
            duplicate=[*ledger[:-1],{**ledger[-1],"sample_id":ledger[0]["sample_id"]}]
            with self.assertRaises(ScoreError):evaluate(data,duplicate,metadata,task_dataset=examples)
            invalid=[*ledger[:-1],{**ledger[-1],"follow":True}]
            with self.assertRaises(ScoreError):evaluate(data,invalid,metadata,task_dataset=examples)


if __name__ == "__main__":
    unittest.main()
