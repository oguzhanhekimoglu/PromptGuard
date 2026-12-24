"""Number formats shared by all human-readable reports."""


def format_ms(value: float | None) -> str:
    """Milliseconds with thousands separators, or ``-`` when unknown."""
    return "-" if value is None else f"{value:,.0f} ms"


def format_count(value: int | None) -> str:
    """Integer with thousands separators, or ``-`` when unknown."""
    return "-" if value is None else f"{value:,}"


def format_rate(value: float | None) -> str:
    """Share as a whole percentage, or ``-`` when unknown."""
    return "-" if value is None else f"{value:.0%}"


def format_interval(bounds: tuple[float, float]) -> str:
    """Confidence interval in whole percent, e.g. ``54-100%``."""
    low, high = bounds
    return f"{low * 100:.0f}-{high:.0%}"


def format_p(value: float | None) -> str:
    """p-value with three decimals, or ``-`` when not tested."""
    if value is None:
        return "-"
    return "<0.001" if value < 0.001 else f"{value:.3f}"  # noqa: PLR2004
