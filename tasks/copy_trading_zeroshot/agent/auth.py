"""Credential-free diagnostic type used by native task adapters."""


class Stop(RuntimeError):
    """Only fixed, credential- and payload-free diagnostic strings."""
