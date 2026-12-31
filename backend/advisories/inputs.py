"""Collect everything the rules need for one woreda from the database."""

from datetime import date, timedelta

from climate.models import ForecastDay, RainfallDay, RainfallNormal
from geo.models import Woreda, Zone

from . import engine
from .models import CropWindow, Season, ThresholdSet

# Long enough to reach back to the start of any season.
PAST_DAYS = 130


def thresholds() -> engine.Thresholds:
    return ThresholdSet.objects.get(in_use=True).as_thresholds()


def seasons_near(zone: Zone, today: date) -> tuple[engine.Season, ...]:
    """The zone's own seasons, or the national ones, as real dates around today."""
    seasons = Season.objects.filter(zone=zone) or Season.objects.filter(zone=None)
    found = [
        engine.Season(season.name_en, *season.period.near(today), season.is_rainy)
        for season in seasons
    ]
    return tuple(sorted(found, key=lambda season: season.start))


def crops_near(zone: Zone, today: date) -> tuple[engine.CropWindow, ...]:
    windows = CropWindow.objects.filter(zone=zone).select_related("crop")
    return tuple(
        engine.CropWindow(
            window.crop.name_en, engine.Stage(window.stage), *window.period.near(today)
        )
        for window in windows
    )


def weather_for(woreda: Woreda, today: date) -> engine.Weather:
    past = RainfallDay.objects.filter(
        woreda=woreda, date__range=(today - timedelta(days=PAST_DAYS), today - timedelta(days=1))
    )
    return engine.Weather(
        today=today,
        past=dict(past.values_list("date", "mm")),
        forecast=tuple(
            engine.Day(day.date, day.rain_mm, day.rain_chance)
            for day in ForecastDay.objects.latest_for(woreda, today)
        ),
        usual={
            (month, dekad): mm
            for month, dekad, mm in RainfallNormal.objects.filter(woreda=woreda).values_list(
                "month", "dekad", "mean_mm"
            )
        },
        seasons=seasons_near(woreda.zone, today),
        crops=crops_near(woreda.zone, today),
    )
