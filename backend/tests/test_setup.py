"""Checks that the project foundation works: database, PostGIS, API and Celery."""

import pytest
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
