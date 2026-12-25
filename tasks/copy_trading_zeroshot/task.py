"""Public modern task: run one role against a bound evidence registry."""

from .benchmark import Evaluation, checked_sample
from .agent import _coin as coin_agent, _timing as timing_agent, _wallet as wallet_agent
from .benchmark import AgentView

_ROLES = {"coin": coin_agent, "timing": timing_agent, "wallet": wallet_agent}


class CopyTrading:
    """Own the trusted evaluation and expose only bound tools to the model."""

    def __init__(self, evaluation):
        if not isinstance(evaluation, Evaluation):
            raise TypeError("pass the Evaluation that issues task samples")
        self.evaluation = evaluation
        self._view = AgentView(evaluation)

    @classmethod
    def from_dataset(cls, data_root, *, task_dataset=None, timing_train_profile=None):
        return cls(Evaluation.from_dataset(data_root, task_dataset=task_dataset,
                                           timing_train_profile=timing_train_profile))

    def sample(self, n, *, seed, scope="all", min_wallet_prior_tokens=16):
        return self.evaluation.sample(n, seed=seed, scope=scope,
                                      min_wallet_prior_tokens=min_wallet_prior_tokens)

    def for_sample(self, sample):
        row = checked_sample(self.evaluation, sample)
        return self._view.for_sample(row["sample_id"])

    def run_with_tool(self, model, sample, *, role):
        if role not in _ROLES:
            raise ValueError("role must be coin, wallet, or timing")
        row = checked_sample(self.evaluation, sample)
        return _ROLES[role].run(model, row, self._view.for_sample(row["sample_id"]))
