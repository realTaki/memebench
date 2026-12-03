"""Modern task's public sample-bound tool registry and legacy runner imports."""

# Preserve the trusted runner imports used by earlier integrations.
from .._copy_trading_core import Evaluation, SAMPLE_COLUMNS, evidence_page, tool_schema
from ._timing_display import timing_display

_TOOL_DESCRIPTIONS = {
    "token_history": "Read swaps involving the sampled token before the decision.",
    "wallet_history": "Read the sampled wallet's swaps before the decision.",
    "timing_amount_quantity": "Read the observed first-buy amounts and TRAIN threshold status.",
    "token_replies": "Read dated replies for the sampled token before the decision.",
    "token_transfers": "Read observed transfers for the sampled token before the decision.",
    "token_launches": "Read launch facts and graduation status at the decision.",
    "wallet_rolling_returns": "Read realized wallet returns and evidence about open positions.",
    "token_early_buy_signals": "Read visible non-creator launch and early buys.",
    "token_ohlcv": "Read point-in-time candle bars with explicit quote units.",
    "token_gradual_bundle_evidence": "Read related transfers and staggered buys.",
    "token_bump_evidence": "Read transfer-linked bump trading evidence at the decision.",
    "token_comment_bot": "Read visible Bot-labelled reply counts; the threshold is three.",
    "token_candlestick_chart": "Render a point-in-time candlestick and SOL-volume image.",
}

_CHART_ARGS = {
    "window_minutes": {"type": "integer", "minimum": 1, "maximum": 2**63 - 1},
    "interval_seconds": {"type": "integer", "minimum": 1,
                         "description": "Bar width for a fixed window; requires window_minutes."},
    "window_end": {"type": "string", "format": "date-time",
                   "description": "Earlier end of a fixed window; requires window_minutes."},
}


class _SampleTools:
    def __init__(self, view, sample_id):
        self.names = view.names
        self.__view = view
        self.__sample_id = sample_id

    @property
    def tool_schemas(self):
        return tuple(tool_schema(name, _TOOL_DESCRIPTIONS[name],
                                 **(_CHART_ARGS if name == "token_candlestick_chart" else {}))
                     for name in self.names)

    def get(self, name, *, limit=100, offset=0, window_minutes=None, interval_seconds=None, window_end=None):
        return self.__view.get(name, id=self.__sample_id, limit=limit, offset=offset,
                               window_minutes=window_minutes, interval_seconds=interval_seconds, window_end=window_end)

    __call__ = get


class AgentView:
    def __init__(self,evaluation):self.__eval=evaluation

    @property
    def names(self):
        base = ('token_history', 'wallet_history', 'timing_amount_quantity')
        if self.__eval.has_context_tools():
            return (*base, 'token_replies', 'token_transfers', 'token_launches',
                    'wallet_rolling_returns', 'token_early_buy_signals', 'token_ohlcv',
                    'token_gradual_bundle_evidence', 'token_bump_evidence', 'token_comment_bot',
                    'token_candlestick_chart')
        return base

    def for_sample(self, sample_id):
        if type(sample_id) is not str or sample_id not in self.__eval.issued:
            raise ValueError('unissued sample id')
        return _SampleTools(self, sample_id)

    def get(self,tool,*,id,limit=100,offset=0,window_minutes=None,interval_seconds=None,window_end=None):
        history = {"token_history": self.__eval.token_history, "wallet_history": self.__eval.wallet_history}
        if (tool not in self.names or type(limit) is not int or not 1<=limit<=1000
                or type(offset) is not int or offset<0 or type(id) is not str or id not in self.__eval.issued):
            raise ValueError("invalid tool, unissued sample id or pagination")
        if window_minutes is not None or interval_seconds is not None or window_end is not None:
            if (tool != "token_candlestick_chart" or type(window_minutes) is not int
                    or not 1 <= window_minutes <= 2**63 - 1):
                raise ValueError("window_minutes requires a candle chart and a positive int64")
            if interval_seconds is not None and (type(interval_seconds) is not int or interval_seconds < 1):
                raise ValueError("interval_seconds must be a positive integer")
            if window_end is not None and type(window_end) is not str:
                raise ValueError("window_end must be an ISO timestamp with timezone")
            t = self.__eval._context(id, tool, window_minutes, interval_seconds, window_end)
        else:
            t = history[tool](id) if tool in history else self.__eval._context(id, tool)
        page = evidence_page(t, offset, limit)
        if tool == "timing_amount_quantity":
            page["rows"] = [timing_display(row) for row in page["rows"]]
        return page
