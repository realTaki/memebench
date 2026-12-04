"""Run only the Coin role: python -m tasks.copy_trading_original.run_coin_agent."""

from .agent.__main__ import entrypoint


if __name__ == "__main__":
    entrypoint(role="coin")
