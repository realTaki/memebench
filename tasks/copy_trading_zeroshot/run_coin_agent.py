"""Run only the Coin role: python -m tasks.copy_trading_zeroshot.run_coin_agent."""

from .agent.__main__ import entrypoint


if __name__ == "__main__":
    entrypoint(role="coin")
