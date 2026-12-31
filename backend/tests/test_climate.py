"""Rainfall maps, usual rain, forecasts and the weather summary."""

from datetime import date, timedelta
from io import StringIO

import httpx
import pytest
from django.contrib.gis.gdal import GDALRaster
from django.contrib.gis.geos import MultiPolygon, Polygon
from django.core.management import CommandError, call_command
from django.urls import reverse

from climate import chirps as chirps_module
from climate.chirps import Chirps, ChirpsError
from climate.dekads import dekad_of, length
from climate.forecasts import SOURCES, NotConnected, get_source, save_forecast
from climate.forecasts.open_meteo import OpenMeteo
from climate.grid import Grid, average, read_window, weights
from climate.models import DataRun, ForecastDay, RainfallDay, RainfallNormal
from climate.rainfall import area_box, load_normals, load_rainfall, normal_of
from climate.skill import check_forecasts
from climate.summary import rain_class, summarise, usual_rain
from climate.tasks import fetch_forecast, update_rainfall
from config.celery import app
from geo.models import Region, Woreda, Zone
from tests.web_folder import serve

TODAY = date(2026, 6, 22)


def box(west, south, east, north) -> MultiPolygon:
    return MultiPolygon(Polygon.from_bbox((west, south, east, north)), srid=4326)


@pytest.fixture
def woreda(db):
    region = Region.objects.create(name_en="Region", code="R")
    zone = Zone.objects.create(name_en="Zone", code="Z", region=region)
    shape = box(39.0, 8.05, 39.15, 8.2)
    return Woreda.objects.create(
        name_en="Alpha",
        code="A",
        zone=zone,
        boundary=shape,
        inner_point=shape.point_on_surface,
        is_active=True,
    )


# --- Ten-day periods -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("day", "expected"),
    [(1, (2, 1)), (10, (2, 1)), (11, (2, 2)), (20, (2, 2)), (21, (2, 3)), (28, (2, 3))],
)
def test_dekads(day, expected):
    assert dekad_of(date(2026, 2, day)) == expected


def test_last_dekad_fills_the_month():
    assert [length(2026, 2, 3), length(2028, 2, 3), length(2026, 7, 3)] == [8, 9, 11]
    assert dekad_of(date(2026, 7, 31)) == (7, 3)


# --- Averages over a woreda ------------------------------------------------------------


def test_average_counts_each_cell_by_its_share():
    # The woreda covers all of cell 10, half of 20, half of 30 and a quarter of 40:
    # (10 + 20/2 + 30/2 + 40/4) / (1 + 0.5 + 0.5 + 0.25) = 45 / 2.25 = 20
    grid = Grid(west=39.0, north=8.2, cell=0.1, rows=[[10, 20], [30, 40]])
    cells = weights(box(39.0, 8.05, 39.15, 8.2), grid)
    assert cells == pytest.approx({(0, 0): 1, (0, 1): 0.5, (1, 0): 0.5, (1, 1): 0.25})
    assert average(grid, cells) == pytest.approx(20)


def test_cells_without_data_are_left_out():
    grid = Grid(west=39.0, north=8.2, cell=0.1, rows=[[10, None], [None, None]])
    cells = weights(box(39.0, 8.05, 39.15, 8.2), grid)
    assert average(grid, cells) == pytest.approx(10)
    empty = Grid(west=39.0, north=8.2, cell=0.1, rows=[[None, None], [None, None]])
    assert average(empty, cells) is None


def make_map(path, value=None):
    """A map of 0.05 degree cells over 38 to 41 E, 7 to 10 N, with -9999 in its first cell."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = [
        float(value if value is not None else r * 100 + c) for r in range(60) for c in range(60)
    ]
    data[0] = -9999.0
    GDALRaster(
        {
            "driver": "GTiff",
            "name": str(path),
            "srid": 4326,
            "width": 60,
            "height": 60,
            "datatype": 6,
            "origin": [38.0, 10.0],
            "scale": [0.05, -0.05],
            "bands": [{"data": data, "nodata_value": -9999.0}],
        }
    )


def test_reads_only_the_cells_in_the_box(tmp_path):
    make_map(tmp_path / "map.tif")
    grid = read_window(tmp_path / "map.tif", (39.0, 8.05, 39.15, 8.2))
    # 1.0 degree east is column 20; 1.8 degrees south is row 36.
    assert grid.rows == [[3620, 3621, 3622], [3720, 3721, 3722], [3820, 3821, 3822]]
    assert (grid.west, grid.north) == pytest.approx((39.0, 8.2))
    corner = read_window(tmp_path / "map.tif", (37.0, 9.95, 38.1, 11.0))
    assert corner.rows == [[None, 1.0]]
    with pytest.raises(ValueError, match="doesn't cover"):
        read_window(tmp_path / "map.tif", (10.0, 10.0, 11.0, 11.0))


# --- CHIRPS, from a small copy of its website ------------------------------------------


@pytest.fixture
def site(tmp_path, monkeypatch):
    monkeypatch.setattr(chirps_module.time, "sleep", lambda seconds: None)
    for name in chirps_module.GDAL_NETWORK_SETTINGS:
        monkeypatch.setenv(name, chirps_module.GDAL_NETWORK_SETTINGS[name])
    monkeypatch.setenv("GDAL_HTTP_MAX_RETRY", "0")
    folder = tmp_path / "site"
    folder.mkdir()
    with serve(folder) as server:
        server.folder = folder
        yield server


def reader(site, woreda, tmp_path) -> Chirps:
    return Chirps(area_box([woreda]), tmp_path / "cache", root=site.url)


def test_daily_rain_is_read_over_the_web_and_final_figures_replace_early_ones(
    site, woreda, tmp_path
):
    day = date(2026, 6, 1)
    early = site.folder / "daily/prelim/sat/2026/chirps-v3.0.prelim.sat.2026.06.01.tif"
    make_map(early, 4)
    missing = load_rainfall(reader(site, woreda, tmp_path), [woreda], day, day + timedelta(days=1))
    assert missing == [day + timedelta(days=1)]
    saved = RainfallDay.objects.get()
    assert (saved.mm, saved.is_preliminary, saved.source) == (4, True, "CHIRPS v3")

    make_map(site.folder / "daily/final/sat/2026/chirps-v3.0.sat.2026.06.01.tif", 6)
    load_rainfall(reader(site, woreda, tmp_path), [woreda], day, day)
    saved = RainfallDay.objects.get()
    assert (saved.mm, saved.is_preliminary) == (6, False)

    site.asked.clear()
    load_rainfall(reader(site, woreda, tmp_path), [woreda], day, day)
    assert site.asked == []  # final days are not read again


def test_normals_carry_on_after_a_dropped_connection(site, woreda, tmp_path):
    for year, value in [(1991, 10), (1992, 20), (1993, 60)]:
        make_map(site.folder / f"dekads/africa/tifs/chirps-v3.0.{year}.01.1.tif", value)
    site.broken = {"1993.01.1"}
    with pytest.raises(ChirpsError, match=r"1993\.01\.1"):
        load_normals(reader(site, woreda, tmp_path), [woreda], 1991, 1993)
    assert not RainfallNormal.objects.exists()

    site.broken = set()
    site.asked.clear()
    assert load_normals(reader(site, woreda, tmp_path), [woreda], 1991, 1993) == 1
    normal = RainfallNormal.objects.get()
    assert (normal.month, normal.dekad, normal.years) == (1, 1, 3)
    assert normal.mean_mm == 30
    assert not any("1991.01.1" in path for path in site.asked)  # kept from the first try


def test_ten_day_files_are_not_confused_with_daily_ones(site, woreda, tmp_path):
    make_map(site.folder / "dekads/africa/tifs/chirps-v3.0.2020.01.01.tif", 1)
    assert reader(site, woreda, tmp_path).dekad(2020, 1, 1) is None


def test_unreachable_site_gives_a_clear_error(woreda, tmp_path):
    client = httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(403)))
    chirps = Chirps(area_box([woreda]), tmp_path, client=client)
    with pytest.raises(ChirpsError, match="Can't open https://data.chc.ucsb.edu"):
        chirps.day(TODAY)


def test_normal_of_thirty_years():
    average_mm, dry, wet = normal_of([float(n) for n in range(1, 31)])
    assert average_mm == 15.5
    assert (dry, wet) == pytest.approx((6.8, 24.2))


def test_real_rain_replaces_made_up_rain(sample_zone, tmp_path, site):
    call_command("load_sample_weather", stdout=StringIO())
    woreda = Woreda.objects.for_farmers().first()
    day = date(2026, 6, 1)
    make_map(site.folder / "daily/final/sat/chirps-v3.0.sat.2026.06.01.tif", 6)
    load_rainfall(reader(site, woreda, tmp_path), [woreda], day, day)
    assert set(woreda.rainfall_days.values_list("source", flat=True)) == {"CHIRPS v3"}
    with pytest.raises(CommandError, match="Real weather is already loaded"):
        call_command("load_sample_weather", stdout=StringIO())


# --- Forecasts -------------------------------------------------------------------------


def open_meteo(answer) -> tuple[OpenMeteo, list[httpx.Request]]:
    asked = []

    def handler(request):
        asked.append(request)
        return httpx.Response(200, json=answer)

    return OpenMeteo(httpx.Client(transport=httpx.MockTransport(handler))), asked


PLACE = {
    "daily": {
        "time": ["2026-06-22", "2026-06-23", "2026-06-24"],
        "precipitation_sum": [0.0, 12.5, None],
        "precipitation_probability_max": [10, None, None],
        "temperature_2m_min": [12.1, 13.0, None],
        "temperature_2m_max": [27.0, 24.4, None],
    }
}


def test_open_meteo_saves_each_day_and_skips_empty_ones(woreda):
    source, asked = open_meteo(PLACE)
    assert save_forecast(source, [woreda], TODAY) == 2
    assert save_forecast(source, [woreda], TODAY) == 2  # a second run replaces the first
    days = list(ForecastDay.objects.latest_for(woreda, TODAY))
    assert [(d.rain_mm, d.rain_chance, d.temp_max) for d in days] == [
        (0, 10, 27),
        (12.5, None, 24.4),
    ]
    assert ForecastDay.objects.count() == 2
    query = asked[0].url.params
    assert query["timezone"] == "Africa/Addis_Ababa"
    assert float(query["latitude"]) == pytest.approx(woreda.inner_point.y, abs=1e-3)


def test_open_meteo_asks_for_all_woredas_at_once(sample_zone):
    woredas = list(Woreda.objects.for_farmers())
    source, asked = open_meteo([PLACE] * len(woredas))
    assert save_forecast(source, woredas, TODAY) == 2 * len(woredas)
    assert len(asked) == 1
    source, _ = open_meteo([PLACE])
    with pytest.raises(ValueError, match="Asked for 10 places, got 1"):
        save_forecast(source, woredas, TODAY)


def test_only_emi_is_official_and_it_says_it_is_not_connected(woreda):
    assert [key for key in SOURCES if get_source(key).is_official] == ["emi"]
    with pytest.raises(NotConnected, match="data agreement"):
        get_source("emi").fetch([woreda], TODAY)
    with pytest.raises(ValueError, match="No forecast source"):
        get_source("guess")


def test_old_forecasts_are_kept_but_not_used_when_out_of_date(woreda):
    for issued, rain in [(TODAY - timedelta(days=1), 1), (TODAY, 2)]:
        ForecastDay.objects.create(
            woreda=woreda, source="Sample", issued_on=issued, date=TODAY, rain_mm=rain
        )
    assert ForecastDay.objects.latest_for(woreda, TODAY).get().rain_mm == 2
    assert not ForecastDay.objects.latest_for(woreda, TODAY + timedelta(days=3)).exists()


# --- Scheduled jobs --------------------------------------------------------------------


def test_forecast_job_saves_every_woreda_and_records_the_run(sample_zone, settings):
    settings.DEMO_DATE = TODAY
    assert fetch_forecast() == 160
    run = DataRun.objects.get()
    assert (run.status, run.message) == ("done", "160 days saved from Sample")
    assert ForecastDay.objects.filter(issued_on=TODAY).count() == 160


def test_a_failed_job_can_be_seen_in_the_admin(sample_zone, admin_client):
    with pytest.raises(NotConnected):
        fetch_forecast.run("emi")
    run = DataRun.objects.get()
    assert run.status == "failed"
    assert run.finished_at
    page = admin_client.get(reverse("admin:climate_datarun_changelist"))
    assert b"data agreement" in page.content


def test_rainfall_job_reports_what_is_not_published(sample_zone, monkeypatch, tmp_path, settings):
    settings.DOWNLOAD_DIR = tmp_path
    monkeypatch.setattr(Chirps, "day", lambda self, day: None)
    assert update_rainfall(days=5) == 0
    assert "5 not published yet" in DataRun.objects.get().message


def test_the_schedule_points_at_real_tasks(settings):
    app.loader.import_default_modules()
    for entry in settings.CELERY_BEAT_SCHEDULE.values():
        assert entry["task"] in app.tasks


# --- Summary and forecast check --------------------------------------------------------


@pytest.mark.parametrize(
    ("total", "expected"),
    [
        (49, (49, "much below normal")),
        (50, (50, "below normal")),
        (74, (74, "below normal")),
        (75, (75, "normal")),
        (125, (125, "normal")),
        (126, (126, "above normal")),
    ],
)
def test_rain_classes_follow_emis_limits(total, expected):
    assert rain_class(total, 100) == expected


def test_no_percentage_in_the_dry_season():
    assert rain_class(3, 1) == (None, "dry season")


def test_usual_rain_adds_up_parts_of_ten_day_periods(woreda):
    for dekad, mean_mm in [(1, 20), (2, 30), (3, 40)]:
        RainfallNormal.objects.create(
            woreda=woreda, month=6, dekad=dekad, mean_mm=mean_mm, p20_mm=0, p80_mm=0, years=30
        )
    # 5 days at 2 mm, 10 at 3 mm and 2 at 4 mm
    assert usual_rain(woreda, date(2026, 6, 6), date(2026, 6, 22)) == pytest.approx(48)
    assert usual_rain(woreda, date(2026, 6, 29), date(2026, 7, 2)) is None


def test_summary_needs_enough_days_to_compare(woreda):
    for month in (5, 6):
        for dekad in (1, 2, 3):
            RainfallNormal.objects.create(
                woreda=woreda, month=month, dekad=dekad, mean_mm=20, p20_mm=0, p80_mm=0, years=30
            )
    for days_ago in range(1, 25):
        RainfallDay.objects.create(woreda=woreda, date=TODAY - timedelta(days=days_ago), mm=2)
    assert summarise(woreda, TODAY).rain_class == "not enough data"
    RainfallDay.objects.create(woreda=woreda, date=TODAY - timedelta(days=25), mm=2)
    summary = summarise(woreda, TODAY)
    assert (summary.past_mm, summary.past_days, summary.rain_class) == (50, 25, "normal")


def test_forecast_check_counts_by_hand(woreda):
    # rain measured, rain forecast the day before
    pairs = [(5, 4), (5, 0), (0, 3), (0, 0), (1, 1)]
    for number, (measured, expected) in enumerate(pairs):
        day = TODAY + timedelta(days=number)
        RainfallDay.objects.create(woreda=woreda, date=day, mm=measured)
        ForecastDay.objects.create(
            woreda=woreda, issued_on=day - timedelta(days=1), date=day, rain_mm=expected
        )
        # Same-day forecasts must not count when we ask about the day before.
        ForecastDay.objects.create(woreda=woreda, issued_on=day, date=day, rain_mm=99)
    [skill] = check_forecasts([woreda], TODAY, TODAY + timedelta(days=4))
    assert (skill.days, skill.right, skill.rainy_days) == (5, 3, 3)
    assert (skill.caught, skill.false_alarms) == (2, 1)
    assert (skill.accuracy, skill.hit_rate) == (60, 67)


def test_weather_summary_covers_every_demo_woreda_without_internet(sample_zone, settings):
    settings.DEMO_DATE = TODAY
    call_command("load_sample_weather", stdout=StringIO())
    call_command("load_sample_weather", stdout=StringIO())  # safe to run again
    out = StringIO()
    call_command("weather_summary", stdout=out)
    text = out.getvalue()
    for woreda in Woreda.objects.for_farmers():
        assert woreda.name_en in text
    assert "Not a real forecast" in text
    assert "no forecast" not in text
    assert "not enough data" not in text
    assert RainfallDay.objects.count() == 10 * 400
    out = StringIO()
    call_command("forecast_check", stdout=out)
    assert "Lume" in out.getvalue()


def test_weather_pages_in_the_admin_are_read_only(admin_client, sample_zone):
    call_command("load_sample_weather", stdout=StringIO())
    for name in ("rainfallday", "rainfallnormal", "forecastday", "datarun"):
        assert admin_client.get(reverse(f"admin:climate_{name}_changelist")).status_code == 200
        assert admin_client.get(reverse(f"admin:climate_{name}_add")).status_code == 403
