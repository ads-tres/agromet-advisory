"""What farmers would have received, if last year's forecasts had been right."""

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import date, timedelta

from climate.dekads import days_between
from climate.models import RainfallDay
from geo.models import Woreda

from . import engine
from .engine.limits import Sent, choose
from .inputs import PAST_DAYS, crops_near, seasons_near, thresholds, weather_for

FORECAST_DAYS = 16
MONDAY = 0


@dataclass
class Replay:
    woreda: Woreda
    counts: Counter = field(default_factory=Counter)
    busiest_week: int = 0

    @property
    def total(self) -> int:
        return self.counts.total()


def perfect_forecast(measured: Mapping[date, float], today: date) -> tuple[engine.Day, ...]:
    """The rain that really fell, as if it had been forecast."""
    days = days_between(today, today + timedelta(days=FORECAST_DAYS - 1))
    return tuple(
        engine.Day(day, measured[day], 80 if measured[day] >= 1 else 20)
        for day in days
        if day in measured
    )


def replay(woreda: Woreda, start: date, end: date) -> Replay:
    limits = thresholds()
    measured = dict(
        RainfallDay.objects.filter(
            woreda=woreda,
            date__range=(start - timedelta(days=PAST_DAYS), end + timedelta(days=FORECAST_DAYS)),
        ).values_list("date", "mm")
    )
    usual = weather_for(woreda, start).usual
    result, sent, weeks = Replay(woreda), [], Counter()
    for today in days_between(start, end):
        first = today - timedelta(days=PAST_DAYS)
        weather = engine.Weather(
            today=today,
            past={day: mm for day, mm in measured.items() if first <= day < today},
            forecast=perfect_forecast(measured, today),
            usual=usual,
            seasons=seasons_near(woreda.zone, today),
            crops=crops_near(woreda.zone, today),
        )
        found = [f.advisory for f in engine.evaluate(weather, limits) if f.advisory]
        for advisory in choose(found, today, today.weekday() == MONDAY, sent):
            sent.append(
                Sent(advisory.product, today, advisory.start, advisory.end, advisory.is_urgent)
            )
            result.counts[advisory.product] += 1
            weeks[today.isocalendar()[:2]] += 1
    return replace(result, busiest_week=max(weeks.values(), default=0))
