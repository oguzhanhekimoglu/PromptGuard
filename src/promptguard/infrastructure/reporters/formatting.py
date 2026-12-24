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
