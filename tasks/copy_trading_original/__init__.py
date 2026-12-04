"""Paper-format CopyTrading task, grounded in current MEMEBench evidence."""

__all__ = ["CopyTradingOriginal", "IdentityError"]


def __getattr__(name):
    # Running the paper agent using a prepared case needs no dataset libraries.
    if name in __all__:
        from . import task
        value = getattr(task, name)
        globals()[name] = value
        return value
    raise AttributeError(f"{__name__!r} has no attribute {name!r}")
