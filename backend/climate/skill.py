"""How often past forecasts were right, compared with the rain that was measured."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta

from geo.models import Woreda

from .models import ForecastDay, RainfallDay
from .summary import RAINY_DAY_MM


@dataclass
class Skill:
    woreda: Woreda
    days: int = 0
    right: int = 0  # rain or no rain, as forecast
    rainy_days: int = 0
    caught: int = 0  # rainy days that were forecast
    false_alarms: int = 0  # rain was forecast but didn't come

    @property
    def accuracy(self) -> int | None:
        return round(self.right / self.days * 100) if self.days else None

    @property
    def hit_rate(self) -> int | None:
        return round(self.caught / self.rainy_days * 100) if self.rainy_days else None


def check_forecasts(
    woredas: Iterable[Woreda], start: date, end: date, lead_days: int = 1
) -> list[Skill]:
    """Compare each day with the forecast made `lead_days` before it."""
    results = []
    for woreda in woredas:
        measured = dict(
            RainfallDay.objects.filter(woreda=woreda, date__range=(start, end)).values_list(
                "date", "mm"
            )
        )
        skill = Skill(woreda)
        forecasts = ForecastDay.objects.filter(woreda=woreda, date__in=measured)
        for issued_on, day, rain_mm in forecasts.values_list("issued_on", "date", "rain_mm"):
            if issued_on != day - timedelta(days=lead_days):
                continue
            expected, came = rain_mm >= RAINY_DAY_MM, measured[day] >= RAINY_DAY_MM
            skill.days += 1
            skill.right += expected == came
            skill.rainy_days += came
            skill.caught += expected and came
            skill.false_alarms += expected and not came
        results.append(skill)
    return results
