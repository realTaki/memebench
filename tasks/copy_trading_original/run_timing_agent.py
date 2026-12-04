"""Run only the Timing role: python -m tasks.copy_trading_original.run_timing_agent."""

from .agent.__main__ import entrypoint


if __name__ == "__main__":
    entrypoint(role="timing")
