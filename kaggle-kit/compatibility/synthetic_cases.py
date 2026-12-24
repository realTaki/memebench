"""In-process-only demonstration roster/scorer; no evaluator files or credentials."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json

import pyarrow as pa

from tasks.copy_trading_modeling.fit_data import FitData, FitEvent
from tasks.copy_trading_modeling.intake import Binding, COUNT, Roster


def fixture():
    t = datetime(2024, 7, 15, tzinfo=timezone.utc)
    bindings = tuple(Binding(i, 0, i-1, t + timedelta(seconds=i), 500+i, i.to_bytes(16, "big"))
                     for i in range(1, COUNT+1))
    doc = {"schema":"memebench-copy-trading-v2-roster-qualification/1","canonical_commit":"0"*40,
           "ordered_signals":[{"ordinal":b.ordinal,
                               "opaque_id_sha256":sha256(b"memebench-v2-id-v1\0"+b.sample_id).hexdigest()}
                              for b in bindings]}
    raw = json.dumps(doc,sort_keys=True).encode()
    return (doc, raw, Roster(t, 500, bindings, sha256(raw).hexdigest()),
            FitData(t, 500, (FitEvent(t-timedelta(seconds=10),499,"Z"*32,"Y"*32,"buy",2.,1.),)))

class FakeEvaluation:
    """Synthetic-only scoring Arrow table, with scorer fields observable only by scorer."""
    def __init__(self, roster):
        self.issued = {}
        self.bind = {b.sample_id.hex():b for b in roster.bindings}
        self.x = self
        self.score_reads = 0
        self.table = pa.Table.from_pylist([
            {"sample_id":b.sample_id,"gross_buy_cost_usd":1.,"gross_sell_proceeds_usd":2.,
             "net_swap_cashflow_usd":1.,"first_trade":{"amount_usd":1.},"replay_status":"reconciled"}
            for b in roster.bindings])

    def issue_direct(self, group, offset, sid):
        b = self.bind[sid]
        assert (group,offset)==(b.row_group,b.offset)
        row = {"sample_id":sid,"token_address":"synthetic-token","wallet_address":"synthetic-wallet",
               "first_buy_timestamp":b.time.isoformat(),"first_buy_block_id":b.block,
               "first_trade":{"must_not_escape":True},"future_label":"HIDDEN",
               "gross_sell_proceeds_usd":2.0}
        self.issued[sid]=(group,offset,row)
        return row

    def read_row_group(self, group, columns):
        assert group==0 and len(self.issued)==COUNT
        self.score_reads+=1
        return self.table.select(columns)
