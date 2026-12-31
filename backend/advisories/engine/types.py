"""What goes into the rules and what comes out."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date, timedelta
from enum import StrEnum
from functools import cached_property

from climate.dekads import days_between, dekad_of, length


class Product(StrEnum):
    HEAVY_RAIN = "heavy_rain"
    RAIN_ONSET = "rain_onset"
    DRY_SPELL = "dry_spell"
    HARVEST_WINDOW = "harvest_window"
    WEEKLY_OUTLOOK = "weekly_outlook"


class Confidence(StrEnum):
    POSSIBLE = "possible"
    LIKELY = "likely"
    VERY_LIKELY = "very_likely"


class Stage(StrEnum):
    PLANTING = "planting"
    GROWING = "growing"
    HARVEST = "harvest"


@dataclass(frozen=True)
class Thresholds:
    """Every number the rules use. There are no defaults: they come from the database."""

    rainy_day_mm: float
    heavy_rain_mm: float
    heavy_rain_lookahead_days: int
    onset_total_mm: float
    onset_days: int
    onset_rainy_days: int
    onset_max_dry_days: int
    onset_check_days: int
    onset_lookahead_days: int
    dry_spell_days: int
    dry_spell_lookahead_days: int
    harvest_dry_days: int
    harvest_lookahead_days: int
    wet_week_from_days: int
    dry_week_up_to_days: int
    drier_below_percent: float
    wetter_above_percent: float
    compare_from_week_mm: float
    likely_from_percent: int
    very_likely_from_percent: int
    min_known_percent: int


@dataclass(frozen=True)
class Day:
    date: date
    rain_mm: float
    chance: int | None = None  # of rain, in percent


@dataclass(frozen=True)
class Season:
    name: str
    start: date
    end: date
    is_rainy: bool


@dataclass(frozen=True)
class CropWindow:
    crop: str
    stage: Stage
    start: date
    end: date


@dataclass(frozen=True)
class Weather:
    """One woreda's weather, as known on the morning of `today`."""

    today: date
    past: Mapping[date, float]  # measured rain, up to yesterday
    forecast: tuple[Day, ...]  # from today, in order
    usual: Mapping[tuple[int, int], float]  # usual rain by (month, ten-day period)
    seasons: tuple[Season, ...] = ()
    crops: tuple[CropWindow, ...] = ()

    @cached_property
    def ahead(self) -> dict[date, Day]:
        return {day.date: day for day in self.forecast if day.date >= self.today}

    def next_days(self, count: int) -> list[Day]:
        """The forecast from today, up to the first missing day."""
        days = []
        for number in range(count):
            day = self.ahead.get(self.today + timedelta(days=number))
            if day is None:
                break
            days.append(day)
        return days

    def rain_on(self, day: date) -> float | None:
        """Measured rain for past days, forecast rain from today on."""
        if day >= self.today:
            return self.ahead[day].rain_mm if day in self.ahead else None
        return self.past.get(day)

    def usual_rain(self, start: date, end: date) -> float | None:
        total = 0.0
        for day in days_between(start, end):
            period = dekad_of(day)
            if period not in self.usual:
                return None
            total += self.usual[period] / length(day.year, *period)
        return total

    def crops_at(self, stage: Stage, start: date, end: date) -> list[str]:
        """Crops at a stage on any day between two dates."""
        return [
            window.crop
            for window in self.crops
            if window.stage == stage and window.start <= end and window.end >= start
        ]


@dataclass(frozen=True)
class Advisory:
    product: Product
    start: date
    end: date
    confidence: Confidence
    action: str  # which action text to use
    evidence: dict = field(default_factory=dict)  # the numbers behind it

    @property
    def is_urgent(self) -> bool:
        """Urgent alerts go out on the day, the rest once a week."""
        return self.product == Product.HEAVY_RAIN

    @property
    def is_dry(self) -> bool:
        """Whether the confidence is about dry weather. Otherwise it's about rain."""
        return (
            self.product in (Product.DRY_SPELL, Product.HARVEST_WINDOW)
            or self.action == "outlook_dry"
        )


@dataclass(frozen=True)
class Finding:
    """What one rule concluded, and why. No advisory means the rule didn't fire."""

    product: Product
    reason: str
    advisory: Advisory | None = None
