"""Checks that the project foundation works: database, PostGIS, API and Celery."""

import os
import subprocess
import sys

import pytest
from django.conf import settings
from django.contrib.gis.geos import Point, Polygon
from django.db import connection
from django.test import Client

from config.celery import ping


@pytest.mark.django_db
def test_postgis_extension_is_available():
    with connection.cursor() as cursor:
        cursor.execute("SELECT PostGIS_Lib_Version()")
        version = cursor.fetchone()[0]
    assert version.startswith("3.")


@pytest.mark.django_db
def test_point_in_polygon_query_runs_in_postgis():
    # A small box around Bahir Dar; the point is inside it.
    box = Polygon.from_bbox((37.30, 11.55, 37.45, 11.65))
    box.srid = 4326
    point = Point(37.39, 11.60, srid=4326)
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT ST_Contains(ST_GeomFromEWKT(%s), ST_GeomFromEWKT(%s))",
            [box.ewkt, point.ewkt],
        )
        assert cursor.fetchone()[0] is True


@pytest.mark.django_db
def test_health_endpoint_reports_ok():
    response = Client().get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] is True
    assert body["postgis"]


def test_api_docs_are_served():
    response = Client().get("/api/docs")
    assert response.status_code == 200


def test_celery_ping_task_runs(settings):
    settings.CELERY_TASK_ALWAYS_EAGER = True
    assert ping.apply().get() == "pong"


@pytest.mark.django_db
def test_admin_login_page_loads():
    response = Client().get("/admin/login/")
    assert response.status_code == 200


EXAMPLE = settings.BASE_DIR.parent / ".env.example"


@pytest.mark.skipif(not EXAMPLE.exists(), reason="The example isn't inside the Docker container")
@pytest.mark.parametrize(
    ("changes", "works"),
    [
        ({}, True),
        ({"DJANGO_DEBUG": "False", "PHONE_KEY": ""}, False),
        ({"DJANGO_DEBUG": "False", "PHONE_KEY": "a long random text"}, True),
        ({"DEMO_MODE": "", "DEMO_DATE": "", "FORECAST_SOURCE": "open-meteo"}, True),
    ],
)
def test_the_example_settings_start_the_app(changes, works):
    """Copying .env.example to .env must be enough for a first start."""
    lines = EXAMPLE.read_text().splitlines()
    pairs = [line.split("=", 1) for line in lines if "=" in line and not line.startswith("#")]
    values = {name: value.strip('"') for name, value in pairs}
    kept = {name: os.environ[name] for name in ("PATH", "HOME") if name in os.environ}
    result = subprocess.run(
        [sys.executable, "manage.py", "check"],
        cwd=settings.BASE_DIR,
        env=kept | values | changes,
        capture_output=True,
        text=True,
    )
    assert (result.returncode == 0) is works, result.stderr[-500:]
    if not works:
        assert "Set PHONE_KEY" in result.stderr
