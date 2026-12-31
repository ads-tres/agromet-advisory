"""Periods that come back every year, such as a season or a planting time."""

from calendar import monthrange
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class YearlyPeriod:
    start_month: int
    start_day: int
    end_month: int
    end_day: int

    def near(self, today: date) -> tuple[date, date]:
        """This period as real dates: the one that contains today, or else the next one."""
        crosses_new_year = (self.end_month, self.end_day) < (self.start_month, self.start_day)
        for year in (today.year - 1, today.year, today.year + 1):
            end = _date(year + crosses_new_year, self.end_month, self.end_day)
            if end >= today:
                return _date(year, self.start_month, self.start_day), end
        raise AssertionError("unreachable")


def _date(year: int, month: int, day: int) -> date:
    return date(year, month, min(day, monthrange(year, month)[1]))
