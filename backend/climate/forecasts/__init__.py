"""Forecast sources. Which one is used is set by FORECAST_SOURCE."""

from django.conf import settings

from .base import ForecastPoint, ForecastSource, NotConnected, save_forecast
from .emi import Emi
from .open_meteo import OpenMeteo
from .sample import SampleForecast

SOURCES = {source.key: source for source in (OpenMeteo, Emi, SampleForecast)}

__all__ = ["ForecastPoint", "NotConnected", "SOURCES", "get_source", "save_forecast"]


def get_source(key: str | None = None) -> ForecastSource:
    key = key or settings.FORECAST_SOURCE
    if key not in SOURCES:
        raise ValueError(f'No forecast source "{key}". Use one of: {", ".join(SOURCES)}')
    return SOURCES[key]()


def source_named(name: str) -> type[ForecastSource] | None:
    """The source behind a saved forecast, for its credit line."""
    return next((source for source in SOURCES.values() if source.name == name), None)
