"""Payload-free chart failure categories for trusted, opt-in diagnostics."""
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
