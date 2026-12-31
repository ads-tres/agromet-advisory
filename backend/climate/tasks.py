"""Scheduled weather jobs. The times are in CELERY_BEAT_SCHEDULE in config/settings.py."""

from datetime import timedelta

import httpx
from celery import shared_task

from config.clock import today
from geo.models import Woreda

from .chirps import Chirps, ChirpsError
from .forecasts import get_source, save_forecast
from .rainfall import area_box, cache_folder, load_rainfall
from .runs import recorded


@shared_task(
    name="climate.fetch_forecast",
    autoretry_for=(httpx.HTTPError,),
    retry_backoff=60,
    max_retries=4,
)
def fetch_forecast(source: str | None = None) -> int:
    """Save today's forecast for every covered woreda."""
    with recorded("Forecast") as run:
        chosen = get_source(source)
        saved = save_forecast(chosen, Woreda.objects.for_farmers(), today())
        run.message = f"{saved} days saved from {chosen.name}"
    return saved


@shared_task(
    name="climate.update_rainfall", autoretry_for=(ChirpsError,), retry_backoff=300, max_retries=3
)
def update_rainfall(days: int = 60) -> int:
    """Save recent rain. Early figures from past weeks are replaced once they're final."""
    with recorded("Rainfall") as run:
        woredas = list(Woreda.objects.for_farmers())
        if not woredas:
            run.message = "No woredas are covered yet"
            return 0
        chirps = Chirps(area_box(woredas), cache_folder())
        end = today() - timedelta(days=1)
        missing = load_rainfall(chirps, woredas, end - timedelta(days=days - 1), end)
        run.message = f"{days - len(missing)} days up to date, {len(missing)} not published yet"
    return days - len(missing)
