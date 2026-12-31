from .base import ForecastSource, NotConnected


class Emi(ForecastSource):
    """The Ethiopian Meteorological Institute, the official source.

    To connect it: read EMI's feed here, return one ForecastPoint per woreda
    and day, and set FORECAST_SOURCE=emi. Nothing else needs to change.
    """

    key = "emi"
    name = "EMI"
    credit = "Forecast by the Ethiopian Meteorological Institute"
    credit_url = "https://www.ethiomet.gov.et"
    is_official = True

    def fetch(self, woredas, today):
        raise NotConnected(
            "EMI's forecast feed isn't connected yet. It needs a data agreement: "
            "see docs/HUMAN-TODO.md."
        )
