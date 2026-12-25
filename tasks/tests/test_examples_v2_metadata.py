"""Official examples metadata is as-of each row, not a private roster supplement."""
import unittest
from copy import deepcopy
from tasks.copy_trading_zeroshot.mcp._data.initial_token_metadata import issued_initial_metadata
from tasks.copy_trading_zeroshot.release import dataset_identity,EXAMPLES_V2_SHA256,EXAMPLES_V2_FILE

class MetadataTest(unittest.TestCase):
    def setUp(self):
        self.row={"token_address":"mint","first_buy_timestamp":"2024-10-19T00:00:00+00:00",
                  "first_buy_block_id":100,"first_trade":{"transaction_id":"buy"},
                  "initial_token_metadata":{"launch_timestamp":"2024-10-18T00:00:00+00:00",
                  "launch_block_id":99,"launch_tx_id":"create","creator_address":"creator",
                  "pumpfun_pool_address":"pool","name":"raw\u202ename","symbol":"T","uri":"ipfs://original",
                  "identity_receipt_sha256":"1"*64,"order_trigger_tx_id":None,"order_block_receipt_sha256":None,
                  "order_launch_index":None,"order_trigger_index":None}}
    def test_strict_prior(self):
        got=issued_initial_metadata(None,self.row)
        self.assertEqual(got["name"],"raw\\u202Ename")
        self.assertEqual((got["symbol"],got["uri"]),("T","ipfs://original"))
        self.assertNotIn("identity_receipt_sha256",got)
        self.assertNotIn("order_trigger_tx_id",got)
        self.assertIsNone(got["description"])
    def test_future_rejected(self):
        for field,val in (("launch_block_id",101),("launch_timestamp","2024-10-20T00:00:00+00:00")):
            bad=deepcopy(self.row);bad["initial_token_metadata"][field]=val
            with self.assertRaises(ValueError):issued_initial_metadata(None,bad)
    def test_earlier_same_slot_requires_exact_proof(self):
        x=self.row["initial_token_metadata"];x["launch_block_id"]=100
        with self.assertRaises(ValueError):issued_initial_metadata(None,self.row)
        x.update(order_trigger_tx_id="buy",order_block_receipt_sha256="2"*64,order_launch_index=2,order_trigger_index=3)
        self.assertEqual(issued_initial_metadata(None,self.row)["name"],"raw\\u202Ename")
        for key,value in (("order_trigger_tx_id","other"),("order_trigger_index",2),("launch_tx_id","buy")):
            bad=deepcopy(self.row);bad["initial_token_metadata"][key]=value
            with self.assertRaises(ValueError):issued_initial_metadata(None,bad)
    def test_unknown_identity_and_no_late_snapshot(self):
        x=self.row["initial_token_metadata"];x["identity_receipt_sha256"]=None
        with self.assertRaises(ValueError):issued_initial_metadata(None,self.row)
        x.update(name=None,symbol=None,uri=None)
        got=issued_initial_metadata(None,self.row)
        self.assertIsNone(got["name"]);self.assertEqual(got["launch_tx_id"],"create")
        self.row["initial_token_metadata"]=None
        self.assertEqual(issued_initial_metadata(None,self.row)["token_address"],"mint")
        self.assertIsNone(issued_initial_metadata(None,self.row)["launch_tx_id"])
    def test_release_pins_distinct(self):
        self.assertEqual(dataset_identity(1)["task"]["version"],1)
        self.assertEqual(dataset_identity(2)["task"]["version"],2)
        self.assertEqual(len(EXAMPLES_V2_SHA256),64)
        self.assertGreater(EXAMPLES_V2_FILE[0],0)

if __name__=="__main__":unittest.main()
