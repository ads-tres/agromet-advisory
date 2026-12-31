"""Today's date, with a switch for demonstrations."""

from datetime import date, timedelta

from django.conf import settings
from django.utils import timezone


def today() -> date:
    """Today in Ethiopia, or DEMO_DATE when one is set.

    Everything that depends on the date asks here, so a demo in January can
    show the start of the main rains in June.
    """
    return settings.DEMO_DATE or timezone.localdate()


def monday_of(day: date) -> date:
    """The day its week began."""
    return day - timedelta(days=day.weekday())
