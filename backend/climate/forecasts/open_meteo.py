from datetime import date

import httpx

from .base import ForecastPoint, ForecastSource

URL = "https://api.open-meteo.com/v1/forecast"
DAYS = 16
FIELDS = {
    "precipitation_sum": "rain_mm",
    "precipitation_probability_max": "rain_chance",
    "temperature_2m_min": "temp_min",
    "temperature_2m_max": "temp_max",
}


class OpenMeteo(ForecastSource):
    """Open-Meteo's free forecast, for the demo only: the free tier is non-commercial."""

    key = "open-meteo"
    name = "Open-Meteo"
    credit = "Weather data by Open-Meteo.com. Not an official forecast."
    credit_url = "https://open-meteo.com/"

    def __init__(self, client: httpx.Client | None = None):
        self.client = client or httpx.Client(timeout=30, transport=httpx.HTTPTransport(retries=3))

    def fetch(self, woredas, today):
        response = self.client.get(
            URL,
            params={
                "latitude": ",".join(f"{w.inner_point.y:.4f}" for w in woredas),
                "longitude": ",".join(f"{w.inner_point.x:.4f}" for w in woredas),
                "daily": ",".join(FIELDS),
                "timezone": "Africa/Addis_Ababa",
                "forecast_days": DAYS,
            },
        )
        response.raise_for_status()
        places = response.json()
        # One place comes back as an object, several as a list in the order we asked.
        places = places if isinstance(places, list) else [places]
        if len(places) != len(woredas):
            raise ValueError(f"Asked for {len(woredas)} places, got {len(places)}")
        return [
            point
            for woreda, place in zip(woredas, places, strict=True)
            for point in self._days(woreda.pk, place["daily"])
        ]

    @staticmethod
    def _days(woreda_id: int, daily: dict) -> list[ForecastPoint]:
        points = []
        for number, day in enumerate(daily["time"]):
            values = {ours: daily[theirs][number] for theirs, ours in FIELDS.items()}
            if values["rain_mm"] is None:
                continue  # the last days are sometimes empty
            points.append(ForecastPoint(woreda_id, date.fromisoformat(day), **values))
        return points
