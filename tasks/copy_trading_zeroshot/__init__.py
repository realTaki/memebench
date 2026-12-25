"""Modern CopyTrading task with sample-bound MEMEBench evidence tools."""

__all__ = ["CopyTrading"]


def __getattr__(name):
    if name == "CopyTrading":
        from .task import CopyTrading
        globals()[name] = CopyTrading
        return CopyTrading
    raise AttributeError(f"{__name__!r} has no attribute {name!r}")
