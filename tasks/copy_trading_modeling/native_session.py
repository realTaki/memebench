"""Trusted native Harbor Modeling state: one Agent, one chronological ledger."""
from __future__ import annotations
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from threading import RLock
import time

from .intake import parse_time, require
from .seeded_roster import FIT_SECONDS, live_seconds
from .session import RunFiles
from .history import PAGINATION_POLICY
from .evidence_projection import validate_projection, initial_metadata, market_page, WITHHELD_RECEIPT
from tasks.copy_trading_zeroshot.mcp._data.initial_token_metadata import initial_token_metadata, SIGNAL_IDENTITY_POLICY, signal_metadata_proof_sha256
from tasks.copy_trading_zeroshot.benchmark import AgentView
from tasks.copy_trading_zeroshot.mcp.query_artifacts import materialize

NS = 10**9
_SIGNAL_TRADE_FIELDS = ("amount_usd", "quote_amount", "quote_token", "token_quantity", "unit_price_usd")


class NativeModelingSession:
    """Fit history ends at T; issued live signals advance the as-of history boundary.

    The same local Agent and history artifacts survive both phases. A fit may
    close early; at its time boundary live starts automatically, without a
    new model context or a separate arbitrary handoff limit.
    """
    def __init__(self, roster, history, evaluator, evidence, query_root, *, clock=time.monotonic_ns,
                 evidence_projection="full", evidence_projection_sha256=None):
        self.roster, self.history, self.evaluation = roster, history, evaluator
        self.evidence_projection, self.evidence_projection_sha256 = validate_projection(evidence_projection, evidence_projection_sha256)
        require(getattr(history,"arm","full")==self.evidence_projection,"Modeling history treatment differs")
        self.size=len(roster.bindings);self.fit_ns=FIT_SECONDS*NS; self.live_ns=live_seconds(self.size)*NS
        require(len({x.sample_id for x in roster.bindings})==self.size and all(x.ordinal==i and x.time>roster.cutoff for i,x in enumerate(roster.bindings,1))
                and all((a.time,a.block,a.sample_id)<(b.time,b.block,b.sample_id) for a,b in zip(roster.bindings,roster.bindings[1:])),"invalid chronological roster")
        require(not evaluator.issued,"evaluation already served another run")
        self.evidence=Path(evidence);self.query_root=Path(query_root)
        self.files=RunFiles(self.evidence/"ledger", count=self.size)
        self.clock=clock;self.lock=RLock();self.phase="fit";self.fit_start=clock();self.fit_end=self.fit_start+self.fit_ns
        self.live_start=self.live_end=None;self.fit_transition=None;self.records=[];self.case_times=[];self.issued=None;self.issued_at=None
        self._progress()

    def _live(self, now, reason):
        self.phase="live";self.fit_transition=reason;self.live_start=now;self.live_end=now+self.live_ns
        self._progress()

    def _advance(self):
        now=self.clock()
        if self.phase=="fit" and now>=self.fit_end:
            self._live(self.fit_end, "fit_deadline")
        if self.phase=="live" and now>=self.live_end:
            self.phase="timeout";self._progress()
        return now

    def _status(self):
        due=self.fit_end if self.phase=="fit" else self.live_end
        r={"phase":self.phase,"fit_transition":self.fit_transition,**self.history.bounds(),
           "seed":self.roster.seed,"size":self.size,
           "submitted":len(self.records),"paper_sample":self.roster.paper_sample,"fit_seconds":FIT_SECONDS,"shared_live_seconds":live_seconds(self.size),
           "remaining_seconds":max(0,(due-self.clock())/NS) if self.phase in ("fit","live") and due is not None else 0}
        return r

    def _progress(self):
        path=self.evidence/"progress.json"; tmp=path.with_suffix(".tmp")
        now=self.clock();due=self.fit_end if self.phase=="fit" else self.live_end
        record={**self._status(),"fit_start_ns":self.fit_start,"live_start_ns":self.live_start,"live_deadline_ns":self.live_end,
                "remaining_seconds":max(0,(due-now)/NS) if due is not None and self.phase not in ("complete","timeout") else 0,
                "issued_ordinal":self.issued["ordinal"] if self.issued is not None else None,
                "updated_utc":datetime.now(timezone.utc).isoformat()}
        tmp.write_text(json.dumps(record,allow_nan=False));tmp.replace(path)

    def dispatch(self, name, args):
        with self.lock:
            self._advance()
            if name=="session_status":
                require(args=={},"status takes no arguments");return self._status()
            require(self.phase in ("fit","live"),"run is closed")
            if name=="history_catalog":
                require(args=={},"catalog takes no arguments")
                return {**self.history.tables(),**self._status()}
            if name=="history_query":
                # All requested pages are point-in-time source artifacts, not
                # raw rows in model context. No cumulative sample or call cap.
                receipt=self.history.query_artifact(self.query_root,**args)
                self._advance();require(self.phase!="timeout","live deadline reached")
                self._progress();return receipt
            if name=="seal_fit":
                require(args=={} and self.phase=="fit","fit already closed")
                self._live(self.clock(), "sealed");return {"sealed":True,**self._status()}
            require(self.phase=="live","finish fit before reading a live signal")
            binding=self.roster.bindings[len(self.records)]
            if name=="current_signal":
                require(args=={},"runner selects the next signal")
                if self.issued is None:
                    item=self.evaluation.issue_direct(binding.row_group,binding.offset,binding.sample_id.hex())
                    require(item["sample_id"]==binding.sample_id.hex() and parse_time(item["first_buy_timestamp"])==binding.time
                            and item["first_buy_block_id"]==binding.block,"issued signal source drift")
                    trade=item.get("first_trade") or {}
                    visible={"ordinal":binding.ordinal,"signal_time":binding.time.isoformat(),"signal_block":binding.block,
                             "token_address":item["token_address"],"wallet_address":item["wallet_address"],
                             "first_trade":{k:trade[k] for k in _SIGNAL_TRADE_FIELDS if k in trade}}
                    now=self._advance();require(self.phase=="live","live deadline reached")
                    # Only the actually issued signal advances visibility, never
                    # the next queued signal or the act of submitting an answer.
                    self.history.advance_bound(binding.time,binding.block)
                    visible.update(initial_metadata(self.evidence_projection, initial_token_metadata(self.history.root,item["token_address"],binding.time,before_block=binding.block,trigger_tx=trade.get("transaction_id"))))
                    now=self._advance();require(self.phase=="live","live deadline reached")
                    self.issued,self.issued_at=visible,now;self._progress()
                return {"signal":dict(self.issued)}
            if name in ("token_market_summary","token_ohlcv"):
                require(self.issued is not None,"issue the current signal before reading live market statistics")
                if self.evidence_projection=="no-derived-finance" and name=="token_ohlcv":
                    return dict(WITHHELD_RECEIPT)
                page=AgentView(self.evaluation).for_sample(binding.sample_id.hex()).get(name,**args)
                if self.evidence_projection!="full":page=market_page(self.evidence_projection,name,page)
                result=page if name=="token_market_summary" or page==WITHHELD_RECEIPT else materialize(
                    self.query_root,self.evidence/"market-query-audit.jsonl",name,args,page)
                self._advance();require(self.phase=="live","live deadline reached")
                return result
            require(name=="submit_follow" and self.issued is not None,"issue the current signal before submitting")
            require(set(args)=={"ordinal","follow"} and type(args["ordinal"]) is int and args["ordinal"]==binding.ordinal
                    and type(args["follow"]) is bool,"submit one Boolean for the issued ordinal")
            decision={"ordinal":binding.ordinal,"sample_id":binding.sample_id.hex(),"follow":args["follow"]}
            self.files.append(decision)
            durable=self.clock()
            if durable>=self.live_end:
                self.phase="timeout";self._progress();require(False,"live deadline reached before durable acceptance")
            # Keep the actual timing receipt next to the durable decision ledger,
            # outside the participant. It contains no query data or hidden label.
            with (self.evidence/"accepted-times.jsonl").open("a") as out:
                out.write(json.dumps({"ordinal":binding.ordinal,"issued_ns":self.issued_at,"durable_ns":durable,
                                      "history_cutoff":self.history.cutoff.isoformat(),
                                      "history_before_block":self.history.before_block})+"\n")
                out.flush();os.fsync(out.fileno())
            self.records.append(decision);self.case_times.append((self.issued_at,durable));self.issued=self.issued_at=None
            if len(self.records)==self.size:self.phase="complete"
            self._progress();return {"accepted":True,"submitted":len(self.records),"complete":self.phase=="complete"}

    def score(self):
        from tasks.copy_trading_zeroshot.score_run import replay_issued
        with self.lock:
            self._advance()
            require(self.phase=="complete" and len(self.records)==self.size and self.files.read_decisions()==self.records
                    and all(self.live_start<=issue<=durable<self.live_end for issue,durable in self.case_times),"incomplete or late Modeling run")
            metrics,_=replay_issued(self.evaluation,[(d["sample_id"],d["follow"]) for d in self.records])
            return {"metrics":metrics,"decisions":self.size,"seed":self.roster.seed,"paper_sample":self.roster.paper_sample,"cutoff":self.roster.cutoff.isoformat(),
                    "history_policy":"progressive-asof-current-signal-v1","history_pagination_policy":PAGINATION_POLICY,"signal_identity_policy":SIGNAL_IDENTITY_POLICY,"signal_metadata_proof_sha256":signal_metadata_proof_sha256(),
                    "evidence_projection":self.evidence_projection,"evidence_projection_sha256":self.evidence_projection_sha256,
                    "history_final_cutoff":self.history.cutoff.isoformat(),"history_final_before_block":self.history.before_block,
                    "roster_sha256":self.roster.commitment,"fit_transition":self.fit_transition,"fit_elapsed_ns":self.live_start-self.fit_start,
                    "live_elapsed_ns":self.case_times[-1][1]-self.live_start,"fit_limit_seconds":FIT_SECONDS,
                    "shared_live_limit_seconds":live_seconds(self.size)}
