from io import StringIO

import pytest
from django.core.management import call_command

from geo.models import Zone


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
    settings.FORECAST_SOURCE = "sample"


@pytest.fixture
def sample_zone(db):
    """East Shewa with made-up shapes: 10 rural woredas and 3 towns."""
    call_command("load_boundaries", sample=True, stdout=StringIO())
    call_command("set_demo_zone", zone="East Shewa", stdout=StringIO())
    return Zone.objects.get()
