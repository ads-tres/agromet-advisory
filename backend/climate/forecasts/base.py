from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from django.db import transaction

from climate.models import ForecastDay
from geo.models import Woreda


class NotConnected(Exception):
    """The source exists but can't be used yet."""


@dataclass(frozen=True)
class ForecastPoint:
    woreda_id: int
    date: date
    rain_mm: float
    rain_chance: int | None = None
    temp_min: float | None = None
    temp_max: float | None = None


class ForecastSource:
    """What every forecast source provides."""

    key: str  # used in FORECAST_SOURCE
    name: str  # saved with each forecast
    credit: str  # shown wherever the forecast appears
    credit_url: str = ""
    is_official: bool = False  # only true for EMI

    def fetch(self, woredas: list[Woreda], today: date) -> list[ForecastPoint]:
        raise NotImplementedError


@transaction.atomic
def save_forecast(source: ForecastSource, woredas: Iterable[Woreda], today: date) -> int:
    """Fetch and save today's forecast. A second run on the same day replaces the first."""
    points = source.fetch(list(woredas), today)
    ids = {point.woreda_id for point in points}
    ForecastDay.objects.filter(woreda__in=ids, issued_on=today).delete()
    ForecastDay.objects.bulk_create(
        ForecastDay(
            woreda_id=point.woreda_id,
            source=source.name,
            issued_on=today,
            date=point.date,
            rain_mm=point.rain_mm,
            rain_chance=point.rain_chance,
            temp_min=point.temp_min,
            temp_max=point.temp_max,
        )
        for point in points
    )
    return len(points)
