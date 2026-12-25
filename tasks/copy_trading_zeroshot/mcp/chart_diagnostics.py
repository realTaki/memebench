"""Payload-free chart failure categories for trusted, opt-in diagnostics."""
MAX_CHART_INTERVAL_SECONDS = 2**63 // 1_000_000
MAX_CHART_SLOTS = 8192
CHART_DEPENDENCY_HINT = "interval_seconds and window_end each require window_minutes. For the adaptive overview, omit all three."
CHART_ARGUMENT_HINTS = {
    "parameter_dependency": CHART_DEPENDENCY_HINT,
    "parameter_value": "Use positive integers within the chart tool's argument bounds. For the adaptive overview, omit all window fields.",
    "cutoff": "Set window_end to a valid timestamp at or before the decision time, or omit window_end to use the decision time.",
    "size": f"Use a representable fixed range with at most {MAX_CHART_SLOTS} bars. Shorten or omit the fixed window; an extremely large interval may also need to be shortened.",
}

CATEGORIES = frozenset({"parameter_dependency", "parameter_value", "cutoff", "size",
                        "renderer_invariant", "unclassified"})


def mark_chart_error(exc, category):
    """Preserve the original exception type, text and throw behavior."""
    if category not in CATEGORIES:
        raise ValueError("Unknown chart diagnostic category")
    exc._memebench_chart_category = category
    return exc


def chart_error(message, category):
    return mark_chart_error(ValueError(message), category)


def chart_error_category(exc):
    category = getattr(exc, "_memebench_chart_category", None)
    return category if type(category) is str and category in CATEGORIES else "unclassified"
