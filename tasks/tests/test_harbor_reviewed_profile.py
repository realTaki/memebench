from datetime import datetime,timezone,timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import json,unittest
from tasks.copy_trading_zeroshot.harbor_batch import reviewed_current_resources

def put(p,data):
    p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(data)+"\n")

class ReviewedProfile(unittest.TestCase):
    def fixture(self,path,*,wrong_cpu=False,missing=False,host_swap=0):
        start=datetime(2026,12,24,6,tzinfo=timezone.utc)
        d=path/"case-001__a"
        resources={name:{"cpus":cpu,"memory_bytes":g*1024**3,"memory_and_swap_bytes":g*1024**3,
                   "kernel_cgroup":{"cpus":cpu+(1 if wrong_cpu else 0),"memory_bytes":g*1024**3,
                                    "swap_bytes":None if name=="mcp-server" else 0}}
                   for name,cpu,g in (("main",1,6),("mcp-server",2,8))}
        put(d/"resources.json",resources)
        put(d/"result.json",{"agent_execution":{"started_at":start.isoformat(),
            "finished_at":(start+timedelta(seconds=20)).isoformat()}})
        put(path/"batch-plan.json",{"synthetic":False,"cases":[{"item":1}]})
        profile={"resource_limits_verified":False,"expected_trials":1,"trials":{} if missing else {d.name:resources}}
        put(path/"resources.json",profile)
        proof=path/"private/no-host-swap-evidence.json"
        put(proof,{"swap_total_bytes_at_review":host_swap,"active_swap_units":0,"kernel_swap_events":[],
            "samples":[{"at":start.isoformat(),"free_kib":0,"used_kib":0},
                       {"at":(start+timedelta(minutes=10)).isoformat(),"free_kib":0,"used_kib":0}]})
        put(path/"private/resource-swap-review.json",{"schema":"memebench-no-host-swap-review-v1",
            "evidence_sha256":sha256(proof.read_bytes()).hexdigest(),
            "resource_sha256":{d.name:sha256((d/"resources.json").read_bytes()).hexdigest()}})
        return profile

    def test_exact_raw_profile_preserved(self):
        with TemporaryDirectory() as t:
            p=Path(t);profile=self.fixture(p);raw=(p/"resources.json").read_bytes()
            r=reviewed_current_resources(p,profile)
            self.assertEqual(r["historically_reviewed_trials"],1)
            self.assertEqual(r["verified_trials"],1)
            self.assertEqual((p/"resources.json").read_bytes(),raw)

    def test_wrong_cpu_missing_receipt_and_actual_host_swap_rejected(self):
        for kwargs in ({"wrong_cpu":True},{"missing":True},{"host_swap":1048576}):
            with self.subTest(kwargs=kwargs),TemporaryDirectory() as t:
                p=Path(t);profile=self.fixture(p,**kwargs)
                with self.assertRaises(ValueError):reviewed_current_resources(p,profile)

    def test_changed_raw_receipt_rejected(self):
        with TemporaryDirectory() as t:
            p=Path(t);profile=self.fixture(p)
            data=profile["trials"]["case-001__a"];data["main"]["container_id"]="altered"
            put(p/"case-001__a/resources.json",data)
            with self.assertRaises(ValueError):reviewed_current_resources(p,profile)

if __name__=="__main__":unittest.main()
