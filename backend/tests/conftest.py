from datetime import date
from io import StringIO
from types import SimpleNamespace

import pytest
from django.core.management import call_command

from config.celery import app
from dashboard.models import Officer
from geo.models import Woreda, Zone

# Background jobs run at once, in the test itself.
app.conf.task_always_eager = True


@pytest.fixture(autouse=True)
def _plain_static_storage(settings):
    """Tests run without collectstatic, so skip the hashed manifest storage."""
    settings.STORAGES = {
        **settings.STORAGES,
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }


@pytest.fixture(autouse=True)
def _settings_do_not_come_from_env_file(settings):
    """A developer's .env must not change what the tests see."""
    settings.DEMO_DATE = None
    settings.DEMO_ZONE = "East Shewa"
    settings.DEMO_MODE = False
    settings.SMS_BACKEND = "log"
    settings.SMS_ALLOWED_NUMBERS = []
    settings.SMS_PRICE_BIRR = None
    settings.SMS_WEBHOOK_SECRET = ""
    settings.TELEGRAM_BOT_TOKEN = settings.TELEGRAM_BOT_USERNAME = ""
    # Fast instead of safe, because tests make many accounts.
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
    settings.FORECAST_SOURCE = "sample"


@pytest.fixture
def sample_zone(db):
    """East Shewa with made-up shapes: 10 rural woredas and 3 towns."""
    call_command("load_boundaries", sample=True, stdout=StringIO())
    call_command("set_demo_zone", zone="East Shewa", stdout=StringIO())
    return Zone.objects.get()


@pytest.fixture
def demo(sample_zone, settings):
    """East Shewa on Monday 22 June 2026, with made-up weather, a calendar and message texts."""
    settings.DEMO_DATE = date(2026, 6, 22)
    for command in ("load_sample_weather", "load_sample_calendar", "load_message_texts"):
        call_command(command, stdout=StringIO())
    call_command("fetch_forecast", source="sample", stdout=StringIO())
    return sample_zone


@pytest.fixture
def officers(sample_zone, django_user_model):
    """A zone officer, a woreda officer for Boset, and an administrator."""

    def add(name, role, **place):
        user = django_user_model.objects.create_user(name, password="a-long-password")
        return Officer.objects.create(user=user, role=role, **place).user

    return SimpleNamespace(
        zone=add("zone", "zone", zone=sample_zone),
        boset=add("boset", "woreda", woreda=Woreda.objects.get(name_en="Boset")),
        admin=add("admin", "admin"),
    )
