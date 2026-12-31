"""Turn CHIRPS maps into rain per woreda, and usual rain per ten-day period."""

from collections import defaultdict
from collections.abc import Callable, Iterable
from datetime import date
from math import ceil, floor
from pathlib import Path
from statistics import mean, quantiles

from django.conf import settings
from django.contrib.gis.db.models import Extent
from django.db import transaction

from geo.models import Woreda

from .chirps import SOURCE, Chirps
from .dekads import days_between
from .grid import Box, Grid, Weights, average, weights
from .models import SAMPLE, RainfallDay, RainfallNormal

MIN_YEARS = 20  # fewer years than this don't make a fair average

Progress = Callable[[str], None]


def cache_folder() -> Path:
    return settings.DATA_DIR / "raw" / "chirps"


def area_box(woredas: Iterable[Woreda]) -> Box:
    """A box around the woredas with a small margin, rounded so it stays the same."""
    ids = [woreda.pk for woreda in woredas]
    west, south, east, north = Woreda.objects.filter(pk__in=ids).aggregate(e=Extent("boundary"))[
        "e"
    ]
    return (
        floor(west * 10 - 1) / 10,
        floor(south * 10 - 1) / 10,
        ceil(east * 10 + 1) / 10,
        ceil(north * 10 + 1) / 10,
    )


class WoredaAverages:
    """Averages maps over woredas. The shares of each cell are worked out only once."""

    def __init__(self, woredas: Iterable[Woreda]):
        self.woredas = list(woredas)
        self._weights: dict[tuple, dict[int, Weights]] = {}

    def of(self, grid: Grid) -> dict[int, float]:
        """Rain per woreda id. Woredas without data are left out."""
        layout = (grid.west, grid.north, grid.cell, len(grid.rows), len(grid.rows[0]))
        if layout not in self._weights:
            self._weights[layout] = {w.pk: weights(w.boundary, grid) for w in self.woredas}
        found = {pk: average(grid, cells) for pk, cells in self._weights[layout].items()}
        return {pk: value for pk, value in found.items() if value is not None}


def normal_of(values: list[float]) -> tuple[float, float, float]:
    """(average, dry year, wet year): one year in five is drier or wetter than the last two."""
    fifths = quantiles(values, n=5, method="inclusive")
    return mean(values), fifths[0], fifths[3]


def load_normals(
    chirps: Chirps,
    woredas: Iterable[Woreda],
    first_year: int = 1991,
    last_year: int = 2020,
    progress: Progress = lambda text: None,
) -> int:
    """Save the usual rain for all 36 ten-day periods of the year. Returns rows saved."""
    averages = WoredaAverages(woredas)
    rows = []
    for month in range(1, 13):
        for dekad in (1, 2, 3):
            totals = defaultdict(list)
            for year in range(first_year, last_year + 1):
                grid = chirps.dekad(year, month, dekad)
                if grid:
                    for pk, mm in averages.of(grid).items():
                        totals[pk].append(mm)
            for pk, values in totals.items():
                if len(values) >= min(MIN_YEARS, last_year - first_year + 1):
                    average_mm, dry, wet = normal_of(values)
                    rows.append(
                        RainfallNormal(
                            woreda_id=pk,
                            month=month,
                            dekad=dekad,
                            mean_mm=round(average_mm, 2),
                            p20_mm=round(dry, 2),
                            p80_mm=round(wet, 2),
                            years=len(values),
                            source=SOURCE,
                        )
                    )
        progress(f"month {month}: {len(rows)} normals so far")
    save_normals(rows)
    return len(rows)


@transaction.atomic
def save_normals(rows: list[RainfallNormal]) -> None:
    ids = {row.woreda_id for row in rows}
    if any(row.source != SAMPLE for row in rows):
        RainfallNormal.objects.filter(woreda__in=ids, source=SAMPLE).delete()
    RainfallNormal.objects.bulk_create(
        rows,
        update_conflicts=True,
        unique_fields=["woreda", "month", "dekad"],
        update_fields=["mean_mm", "p20_mm", "p80_mm", "years", "source"],
        batch_size=500,
    )


def load_rainfall(
    chirps: Chirps,
    woredas: Iterable[Woreda],
    start: date,
    end: date,
    progress: Progress = lambda text: None,
) -> list[date]:
    """Save daily rain. Days already final are skipped. Returns the days not published yet."""
    averages = WoredaAverages(woredas)
    ids = {woreda.pk for woreda in averages.woredas}
    have = defaultdict(set)
    final = RainfallDay.objects.filter(
        woreda__in=ids, date__range=(start, end), is_preliminary=False, source=SOURCE
    )
    for day, pk in final.values_list("date", "woreda_id"):
        have[day].add(pk)

    missing = []
    for number, day in enumerate(days_between(start, end), 1):
        if have[day] == ids:
            continue
        found = chirps.day(day)
        if found is None:
            missing.append(day)
            continue
        grid, early = found
        save_days(
            [
                RainfallDay(
                    woreda_id=pk, date=day, mm=round(mm, 2), is_preliminary=early, source=SOURCE
                )
                for pk, mm in averages.of(grid).items()
            ]
        )
        if number % 30 == 0:
            progress(f"up to {day}")
    return missing


@transaction.atomic
def save_days(rows: list[RainfallDay]) -> None:
    if any(row.source != SAMPLE for row in rows):
        # Real data replaces the made-up days, all of them, so the two never mix.
        RainfallDay.objects.filter(
            woreda__in={row.woreda_id for row in rows}, source=SAMPLE
        ).delete()
    RainfallDay.objects.bulk_create(
        rows,
        update_conflicts=True,
        unique_fields=["woreda", "date"],
        update_fields=["mm", "is_preliminary", "source"],
        batch_size=1000,
    )
