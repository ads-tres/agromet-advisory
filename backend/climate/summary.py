"""One woreda's weather at a glance: recent rain, how unusual it is, and the days ahead."""

from dataclasses import dataclass
from datetime import date, timedelta

from geo.models import Woreda

from .dekads import days_between, dekad_of, length
from .models import ForecastDay, RainfallDay, RainfallNormal

RAINY_DAY_MM = 1.0
PAST_DAYS = 30
NOT_ENOUGH = "not enough data"
DRY_SEASON = "dry season"
MIN_NORMAL_MM = 10  # below this a percentage says nothing: 3 mm would be "300% of normal"


def rain_class(total: float, normal: float) -> tuple[int | None, str]:
    """(percent of normal, EMI's name for it)."""
    if normal < MIN_NORMAL_MM:
        return None, DRY_SEASON
    percent = round(total / normal * 100)
    if percent < 50:
        return percent, "much below normal"
    if percent < 75:
        return percent, "below normal"
    if percent <= 125:
        return percent, "normal"
    return percent, "above normal"


def usual_rain(woreda: Woreda, start: date, end: date) -> float | None:
    """The usual rain between two dates, or None if the normals aren't loaded."""
    normals = {(n.month, n.dekad): n.mean_mm for n in RainfallNormal.objects.filter(woreda=woreda)}
    total = 0.0
    for day in days_between(start, end):
        period = dekad_of(day)
        if period not in normals:
            return None
        total += normals[period] / length(day.year, *period)
    return total


@dataclass
class WeatherSummary:
    woreda: Woreda
    past_mm: float
    past_days: int  # days with a measurement, out of 30
    normal_mm: float | None
    percent: int | None
    rain_class: str
    forecast: list[ForecastDay]

    @property
    def next_week(self) -> list[ForecastDay]:
        return self.forecast[:7]

    @property
    def next_week_mm(self) -> float:
        return sum(day.rain_mm for day in self.next_week)

    @property
    def next_week_rainy_days(self) -> int:
        return sum(day.rain_mm >= RAINY_DAY_MM for day in self.next_week)


def summarise(woreda: Woreda, today: date) -> WeatherSummary:
    start, end = today - timedelta(days=PAST_DAYS), today - timedelta(days=1)
    rain = list(
        RainfallDay.objects.filter(woreda=woreda, date__range=(start, end)).values_list(
            "mm", flat=True
        )
    )
    normal = usual_rain(woreda, start, end)
    percent, name = None, NOT_ENOUGH
    if normal is not None and len(rain) >= PAST_DAYS - 5:
        percent, name = rain_class(sum(rain), normal)
    return WeatherSummary(
        woreda=woreda,
        past_mm=sum(rain),
        past_days=len(rain),
        normal_mm=normal,
        percent=percent,
        rain_class=name,
        forecast=list(ForecastDay.objects.latest_for(woreda, today)),
    )
