"""Made-up weather for East Shewa, so everything works without internet.

The seasons follow the area's usual pattern: small rains in spring, the main
rains from late June to September. The last 30 days and the coming 16 follow
one of five stories, so that a demo shows every kind of message. The same
woreda and date always give the same weather.
"""

from datetime import date, timedelta
from random import Random

from geo.models import Woreda

from .dekads import days_between, dekad_of, length
from .forecasts.base import ForecastPoint
from .models import SAMPLE, ForecastDay, RainfallDay, RainfallNormal
from .rainfall import save_days, save_normals

# Rough monthly rain in mm, January to December. Not measured.
MONTHS = [12, 22, 45, 55, 48, 78, 205, 195, 92, 28, 10, 8]
WETTER_OR_DRIER = {"Gimbichu": 1.2, "Fentale": 0.65, "Adami Tulu Jido Kombolcha": 0.85}

# Per story: rain in the last 30 days, then rain and its chance in the next 16.
STORIES = {
    "rains starting": (
        [0, 0, 1, 0, 0, 3, 0, 0, 0, 0, 4, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 5, 0, 0, 0, 0, 0, 3, 0, 0],
        [1, 6, 9, 0, 11, 7, 3, 0, 8, 5, 0, 6, 10, 2, 0, 7],
        [35, 70, 80, 40, 85, 75, 60, 30, 70, 65, 35, 60, 65, 50, 40, 55],
    ),
    "dry spell": (
        [0, 2, 0, 0, 1, 0, 6, 9, 0, 8, 5, 0, 3, 7, 0, 4, 0, 6, 0, 2, 5, 0, 3, 0, 4, 0, 1, 0, 0, 0],
        [0, 0, 0, 0, 0.4, 0, 0, 0, 0, 3, 6, 0, 8, 4, 0, 5],
        [10, 5, 5, 10, 20, 15, 10, 10, 20, 55, 60, 35, 60, 55, 40, 50],
    ),
    "heavy rain": (
        [0, 4, 6, 0, 3, 8, 0, 2, 7, 5, 0, 6, 9, 0, 3, 4, 0, 8, 2, 0, 5, 7, 0, 6, 3, 9, 0, 4, 8, 6],
        [6, 12, 44, 21, 5, 0, 3, 8, 2, 0, 6, 9, 4, 0, 5, 7],
        [65, 80, 90, 85, 60, 35, 50, 65, 50, 35, 55, 60, 55, 40, 50, 55],
    ),
    "steady rain": (
        [0, 3, 0, 0, 5, 0, 7, 0, 2, 6, 0, 4, 0, 8, 0, 3, 5, 0, 0, 6, 0, 4, 2, 0, 5, 0, 3, 6, 0, 2],
        [4, 0, 6, 3, 0, 7, 2, 5, 0, 4, 6, 0, 3, 8, 0, 4],
        [60, 35, 65, 55, 35, 70, 50, 60, 40, 55, 60, 40, 50, 65, 40, 55],
    ),
    "dry week": (
        [4, 0, 7, 3, 0, 0, 5, 0, 2, 0, 6, 0, 0, 3, 0, 0, 4, 0, 0, 2, 0, 0, 0, 3, 0, 0, 0, 1, 0, 0],
        [0, 0, 0.3, 0, 0, 0, 2, 5, 0, 3, 0, 4, 6, 0, 2, 3],
        [10, 10, 20, 15, 10, 25, 45, 55, 35, 50, 35, 50, 55, 40, 45, 50],
    ),
}


def story_of(woreda: Woreda) -> str:
    """Stories go round the woredas of a zone in the order of their names."""
    names = sorted(woreda.zone.woredas.filter(is_town=False).values_list("name_en", flat=True))
    place = names.index(woreda.name_en) if woreda.name_en in names else 0
    return list(STORIES)[place % len(STORIES)]


def usual_dekad(woreda: Woreda, month: int, dekad: int) -> float:
    before, this, after = MONTHS[month - 2], MONTHS[month - 1], MONTHS[month % 12]
    slope = (after - before) / 8 * (dekad - 2)
    return max(this + slope, 1) / 3 * WETTER_OR_DRIER.get(woreda.name_en, 1.0)


def past_day(woreda: Woreda, day: date, today: date, story: str) -> float:
    days_ago = (today - day).days
    if 1 <= days_ago <= 30:
        return float(STORIES[story][0][30 - days_ago])
    month, dekad = dekad_of(day)
    usual = usual_dekad(woreda, month, dekad) / length(day.year, month, dekad)
    dice = Random(f"{woreda.name_en} {day}")  # noqa: S311
    chance = min(usual / 9, 0.8)
    return round(dice.expovariate(chance / usual), 1) if dice.random() < chance else 0.0


def coming_days(woreda: Woreda, today: date) -> list[ForecastPoint]:
    _, rain, chance = STORIES[story_of(woreda)]
    return [
        ForecastPoint(
            woreda_id=woreda.pk,
            date=today + timedelta(days=number),
            rain_mm=float(mm),
            rain_chance=percent,
            temp_min=13.0 if mm else 11.5,
            temp_max=24.0 if mm else 28.0,
        )
        for number, (mm, percent) in enumerate(zip(rain, chance, strict=True))
    ]


def old_forecast(woreda: Woreda, issued: date, measured: dict[date, float]) -> list[ForecastPoint]:
    """A past forecast that was right most of the time, and more often for the first days."""
    points = []
    for lead in range(7):
        day = issued + timedelta(days=lead)
        if day not in measured:
            break
        dice = Random(f"{woreda.name_en} {issued} {lead}")  # noqa: S311
        wet = (measured[day] >= 1) == (dice.random() < 0.88 - 0.03 * lead)
        rain = round(max(measured[day], 1) * dice.uniform(0.6, 1.5), 1) if wet else 0.0
        points.append(ForecastPoint(woreda.pk, day, rain, 70 if wet else 20))
    return points


def load_sample_weather(woredas: list[Woreda], today: date, days: int = 400) -> None:
    """Usual rain, past rain and 60 past forecasts for each woreda."""
    normals, rain, forecasts = [], [], []
    for woreda in woredas:
        story = story_of(woreda)
        for month in range(1, 13):
            for dekad in (1, 2, 3):
                usual = usual_dekad(woreda, month, dekad)
                normals.append(
                    RainfallNormal(
                        woreda=woreda,
                        month=month,
                        dekad=dekad,
                        mean_mm=round(usual, 1),
                        p20_mm=round(usual * 0.6, 1),
                        p80_mm=round(usual * 1.4, 1),
                        years=30,
                        source=SAMPLE,
                    )
                )
        measured = {
            day: past_day(woreda, day, today, story)
            for day in days_between(today - timedelta(days=days), today - timedelta(days=1))
        }
        rain += [
            RainfallDay(woreda=woreda, date=day, mm=mm, source=SAMPLE)
            for day, mm in measured.items()
        ]
        for issued in days_between(today - timedelta(days=60), today - timedelta(days=1)):
            forecasts += [
                ForecastDay(
                    woreda=woreda,
                    source=SAMPLE,
                    issued_on=issued,
                    date=point.date,
                    rain_mm=point.rain_mm,
                    rain_chance=point.rain_chance,
                )
                for point in old_forecast(woreda, issued, measured)
            ]
    save_normals(normals)
    save_days(rain)
    ForecastDay.objects.filter(woreda__in=woredas, source=SAMPLE).delete()
    ForecastDay.objects.bulk_create(forecasts, batch_size=1000, ignore_conflicts=True)
