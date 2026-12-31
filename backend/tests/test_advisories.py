"""Rule settings, calendars and the commands around the rule engine."""

from datetime import date, timedelta
from io import StringIO

import pytest
from django.core.exceptions import ValidationError
from django.core.management import CommandError, call_command
from django.db import IntegrityError, transaction
from django.urls import reverse

from advisories.engine import Product
from advisories.inputs import seasons_near, thresholds, weather_for
from advisories.models import Crop, CropWindow, Season, ThresholdSet
from advisories.replay import replay
from climate.models import RainfallDay
from geo.models import Woreda, Zone

TODAY = date(2026, 6, 22)

pytestmark = pytest.mark.django_db


@pytest.fixture
def demo(sample_zone, settings):
    settings.DEMO_DATE = TODAY
    call_command("load_sample_weather", stdout=StringIO())
    call_command("load_sample_calendar", stdout=StringIO())
    call_command("load_message_texts", stdout=StringIO())


def test_first_settings_are_a_draft_with_sources():
    draft = ThresholdSet.objects.get(in_use=True)
    assert (draft.heavy_rain_mm, draft.onset_total_mm, draft.dry_spell_days) == (30, 20, 7)
    assert "EMI" in draft.source
    assert draft.approved_by == ""
    assert thresholds().heavy_rain_mm == 30


def test_a_new_version_takes_the_old_one_out_of_use(admin_client):
    draft = ThresholdSet.objects.get()
    form = {
        f.name: getattr(draft, f.name) if getattr(draft, f.name) is not None else ""
        for f in draft._meta.fields
        if f.name not in ("id", "in_use")
    }
    url = reverse("admin:advisories_thresholdset_add")
    response = admin_client.post(url, form | {"version": "2", "in_use": "on", "heavy_rain_mm": 40})
    assert response.status_code == 302
    assert ThresholdSet.objects.get(in_use=True).version == "2"
    assert thresholds().heavy_rain_mm == 40
    # The database itself refuses two sets in use.
    with pytest.raises(IntegrityError), transaction.atomic():
        ThresholdSet.objects.filter(version="2026-12 draft").update(in_use=True)


def test_approved_settings_cannot_be_changed(admin_client):
    draft = ThresholdSet.objects.get()
    ThresholdSet.objects.update(approved_by="EMI", approved_on=TODAY)
    url = reverse("admin:advisories_thresholdset_change", args=[draft.pk])
    admin_client.post(url, {"in_use": "on", "heavy_rain_mm": 99})
    draft.refresh_from_db()
    assert draft.heavy_rain_mm == 30


def test_a_zones_own_season_wins_over_the_national_one(sample_zone):
    assert [s.name for s in seasons_near(sample_zone, TODAY)] == ["Kiremt", "Bega", "Belg"]
    Season.objects.create(
        name_en="Kiremt", zone=sample_zone, start_month=6, start_day=10, end_month=9, end_day=15
    )
    [season] = seasons_near(sample_zone, TODAY)
    assert (season.start, season.end) == (date(2026, 6, 10), date(2026, 9, 15))


def test_sample_calendar_is_marked_and_keeps_real_dates(sample_zone):
    call_command("load_sample_calendar", stdout=StringIO())
    assert CropWindow.objects.count() == 18
    assert not any(window.is_approved for window in CropWindow.objects.all())
    CropWindow.objects.filter(crop__name_en="Teff", stage="planting").update(
        start_day=5, approved_by="Zone office"
    )
    out = StringIO()
    call_command("load_sample_calendar", stdout=out)
    teff = CropWindow.objects.get(crop__name_en="Teff", stage="planting")
    assert (teff.start_day, teff.is_approved) == (5, True)
    assert "18 dates were already there" in out.getvalue()


def test_approving_a_sample_window_needs_a_real_source(sample_zone):
    window = CropWindow(
        zone=sample_zone,
        crop=Crop.objects.create(name_en="Teff"),
        stage="planting",
        start_month=7,
        start_day=1,
        end_month=8,
        end_day=1,
        source="Sample, not approved",
        approved_by="Someone",
    )
    with pytest.raises(ValidationError, match="Name the office"):
        window.full_clean()


def test_weather_for_the_rules_stops_at_yesterday(demo):
    woreda = Woreda.objects.for_farmers().first()
    weather = weather_for(woreda, TODAY)
    assert max(weather.past) == TODAY - timedelta(days=1)
    assert weather.forecast[0].date == TODAY
    assert len(weather.usual) == 36
    assert {crop.crop for crop in weather.crops} >= {"Teff", "Wheat"}


def test_explain_says_which_rules_fired_and_why(demo):
    out = StringIO()
    call_command("explain_advisories", woreda="gimbichu", stdout=out)
    text = out.getvalue()
    assert "44 mm in a day is forecast for 24 Jun" in text
    assert "No crop is due for harvest now." in text
    assert "farmers would get: heavy_rain, weekly_outlook" in text
    with pytest.raises(CommandError, match="Covered: Ada'a"):
        call_command("explain_advisories", woreda="Nowhere", stdout=StringIO())


def test_a_demo_shows_every_june_message(demo):
    texts = {}
    for woreda in Woreda.objects.for_farmers():
        out = StringIO()
        call_command("explain_advisories", woreda=woreda.code, stdout=out)
        lines = out.getvalue().splitlines()
        texts[woreda.name_en] = next(line for line in lines if "farmers would get" in line)
        assert sum("Afaan Oromo, " in line for line in lines) >= 1  # the message itself
    together = " ".join(texts.values())
    for product in ("heavy_rain", "rain_onset", "dry_spell", "weekly_outlook"):
        assert product in together


def test_replay_never_sends_more_than_the_limits_allow(demo, tmp_path):
    result = replay(Woreda.objects.for_farmers().first(), date(2025, 9, 1), date(2026, 3, 1))
    mondays = 26
    weekly = result.total - result.counts[Product.HEAVY_RAIN]
    assert weekly <= mondays
    assert result.counts[Product.HARVEST_WINDOW] > 0
    page = tmp_path / "replay.md"
    call_command("replay_advisories", days=60, output=page, stdout=StringIO())
    text = page.read_text()
    assert "made-up weather" in text
    assert text.count("\n| ") == 11  # the heading and ten woredas


def test_replay_of_one_known_week(sample_zone):
    call_command("load_sample_calendar", stdout=StringIO())
    woreda = Woreda.objects.for_farmers().first()
    # Dry all along except for one very wet day, Wednesday 12 August.
    start = date(2026, 8, 10)
    RainfallDay.objects.bulk_create(
        RainfallDay(woreda=woreda, date=day, mm=50 if day == date(2026, 8, 12) else 0)
        for day in (date(2026, 5, 1) + timedelta(days=n) for n in range(150))
    )
    result = replay(woreda, start, start + timedelta(days=6))
    # Monday: an alert for Wednesday, and one weekly message. No repeats on other days.
    assert result.counts == {Product.HEAVY_RAIN: 1, Product.DRY_SPELL: 1}
    assert result.busiest_week == 2


def test_admin_pages_open(admin_client, demo):
    for name in ("thresholdset", "season", "crop", "cropwindow"):
        url = reverse(f"admin:advisories_{name}_changelist")
        assert admin_client.get(url).status_code == 200
    assert Zone.objects.get().crop_windows.count() == 18
