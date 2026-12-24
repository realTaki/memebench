"""Versioned source-outcome predictions shared by the modern agent and trusted scorer."""

BINARY_V1 = "profit_vs_not_v1"
OUTCOME3_V2 = "source_outcome3_v2"
FOLLOW_V1 = "fixed_usd_source_return_v1"
PROTOCOLS = (BINARY_V1, OUTCOME3_V2)
OUTCOMES = ("profit", "loss", "break_even")


def valid_protocol(protocol):
    return type(protocol) is str and protocol in PROTOCOLS


def valid_outcome(value):
    return type(value) is str and value in OUTCOMES


def valid_prediction(protocol, value):
    if protocol == BINARY_V1:
        return type(value) is bool
    if protocol == OUTCOME3_V2:
        return valid_outcome(value)
    return False
