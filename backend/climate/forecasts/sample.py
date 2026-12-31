from .base import ForecastSource


class SampleForecast(ForecastSource):
    """Made-up weather, for tests and for demos without internet."""

    key = "sample"
    name = "Sample"
    credit = "Made-up weather for the demo. Not a real forecast."

    def fetch(self, woredas, today):
        from climate.sample import coming_days

        return [point for woreda in woredas for point in coming_days(woreda, today)]
