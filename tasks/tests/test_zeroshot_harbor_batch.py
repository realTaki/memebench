"""No-model checks for the native task generator and authoritative Harbor clock."""
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime, timezone, timedelta
import json
import tomllib
import unittest

from tasks._harbor.zeroshot_job import prepare
from tasks.copy_trading_zeroshot.harbor_batch import reconcile_trial, synthetic_id, atomic_json


class ZeroShotNativeBatchTests(unittest.TestCase):
    def test_seed_size_and_native_taskset_are_reproducible(self):
        template = Path(__file__).resolve().parents[1]/"copy_trading_zeroshot/harbor"
        with TemporaryDirectory() as directory:
            root = Path(directory)
            first = prepare(template, root/"first", [1,2,3], seed=73, size=3, synthetic=True)
            repeat = prepare(template, root/"repeat", [1,2,3], seed=73, size=3, synthetic=True)
            self.assertEqual(first, repeat)
            self.assertEqual(first["seed"],73)
            self.assertEqual(first["size"],3)
            self.assertEqual([c["timeout_sec"] for c in first["cases"]],[300,300,8])
            second = prepare(template, root/"second", [1,2], seed=17, size=2)
            self.assertEqual(len(second["cases"]),2)
            self.assertNotEqual(first, second)
            for i in (1,2):
                t=root/"second"/f"case-{i:03d}"
                config=tomllib.loads((t/"task.toml").read_text())
                self.assertEqual(config["agent"]["timeout_sec"],300)
                compose=(t/"environment/docker-compose.yaml").read_text()
                self.assertIn(f'MEME_CASE: "{i}"',compose)
                self.assertIn('MEME_SEED: "17"',compose)
                self.assertIn('MEME_SIZE: "2"',compose)
                self.assertIn("networks: [evidence]",compose)
                self.assertNotIn("networks: [default, evidence]",compose)
        first_ids=[synthetic_id(73,3,i)[0] for i in (1,2,3)]
        self.assertEqual(first_ids,[synthetic_id(73,3,i)[0] for i in (1,2,3)])
        self.assertNotEqual(first_ids,[synthetic_id(17,3,i)[0] for i in (1,2,3)])
        self.assertEqual(len(set(first_ids)),3)

    def test_harbor_clock_and_failure_classification(self):
        start=datetime(2026,1,1,tzinfo=timezone.utc)
        stop=start+timedelta(seconds=300)
        trial={"agent_execution":{"started_at":start.isoformat(),"finished_at":stop.isoformat()},
               "exception_info":None}
        expected={"item":1,"sample_id":"a"*32,"release":None}
        receipt={**expected,"synthetic":True,"status":"submitted","follow":True,
                 "submitted_at":(start+timedelta(seconds=99)).isoformat()}
        args={"timeout":300,"expected":expected,"synthetic":True}
        self.assertEqual(reconcile_trial(trial,receipt,**args)["status"],"answered")
        timed={**trial,"exception_info":{"exception_type":"AgentTimeoutError"}}
        late={**receipt,"submitted_at":stop.isoformat()}
        self.assertEqual(reconcile_trial(timed,late,**args)["follow"],False)
        no_answer={**receipt,"status":"unanswered","submitted_at":None,"follow":None}
        self.assertEqual(reconcile_trial(timed,no_answer,**args)["status"],"timeout")
        with self.assertRaises(ValueError):reconcile_trial(trial,no_answer,**args)
        failed={**trial,"exception_info":{"exception_type":"NonZeroAgentExitCodeError"}}
        with self.assertRaises(ValueError):reconcile_trial(failed,no_answer,**args)
        with self.assertRaises(ValueError):reconcile_trial(trial,{**receipt,"sample_id":"b"*32},**args)

    def test_trusted_receipt_is_atomic_and_private(self):
        with TemporaryDirectory() as directory:
            p=Path(directory)/"ledger.json"
            atomic_json(p,{"status":"unanswered"})
            atomic_json(p,{"status":"submitted","follow":True})
            self.assertEqual(json.loads(p.read_bytes()),{"status":"submitted","follow":True})
            self.assertEqual(p.stat().st_mode & 0o777,0o600)
            self.assertFalse(p.with_suffix(".partial").exists())


if __name__=="__main__":
    unittest.main()
