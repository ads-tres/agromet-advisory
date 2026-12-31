"""Ten-day periods ("dekads"): days 1 to 10, 11 to 20, and 21 to the end of the month."""

from calendar import monthrange
from datetime import date, timedelta


def dekad_of(day: date) -> tuple[int, int]:
    """(month, 1 to 3) for a date."""
    return day.month, min((day.day - 1) // 10 + 1, 3)


def length(year: int, month: int, dekad: int) -> int:
    return 10 if dekad < 3 else monthrange(year, month)[1] - 20


def days_between(start: date, end: date) -> list[date]:
    """Every day from start to end, both included."""
    return [start + timedelta(days=n) for n in range((end - start).days + 1)]
