"""Woredas: loading boundaries, choosing the zone, finding a point, admin pages."""

import json
import shutil
import subprocess
from pathlib import Path
from zipfile import ZipFile

import pytest
from django.contrib.gis.geos import Point
from django.core.management import CommandError, call_command
from django.urls import reverse

from geo.boundaries import SAMPLE_FILE, BoundaryFileError, load, read_rows
from geo.models import Region, Woreda, Zone
from geo.names import NAMES_FILE, apply_names

FIXTURE = Path(__file__).parent / "fixtures" / "three_woredas.geojson"

pytestmark = pytest.mark.django_db


@pytest.fixture
def three_woredas(settings):
    settings.DEMO_ZONE = "Test Zone"
    load(FIXTURE, source="Test file")
    call_command("set_demo_zone", zone="Test Zone")


def test_names_fall_back_to_english():
    region = Region(name_en="Oromia", name_om="Oromiyaa")
    assert region.name_in("om") == "Oromiyaa"
    assert region.name_in("am") == "Oromia"


def test_load_saves_places_and_repairs_a_broken_shape():
    result = load(FIXTURE, source="Test file")
    assert (result.created, result.updated, result.repaired) == (3, 0, 1)
    assert Zone.objects.get().region.name_en == "Test Region"
    beta = Woreda.objects.get(name_en="Beta")
    assert beta.boundary.valid
    assert beta.boundary.area > 0
    assert beta.source == "Test file"
    assert list(Woreda.objects.filter(is_town=True).values_list("name_en", flat=True)) == [
        "Gamma Town"
    ]


def test_loading_twice_updates_and_keeps_our_own_details():
    load(FIXTURE, source="First")
    Woreda.objects.filter(name_en="Alpha").update(name_am="አልፋ", is_active=True)
    result = load(FIXTURE, source="Second")
    assert (result.created, result.updated) == (0, 3)
    assert Woreda.objects.count() == 3
    alpha = Woreda.objects.get(name_en="Alpha")
    assert (alpha.name_am, alpha.is_active, alpha.source) == ("አልፋ", True, "Second")


def test_zipped_shapefile_loads_the_same_places(tmp_path):
    # Shapefiles are what OCHA and FEWS NET publish most often.
    ogr2ogr = shutil.which("ogr2ogr")
    subprocess.run([ogr2ogr, tmp_path / "eth_adm3.shp", FIXTURE], check=True, capture_output=True)
    archive = tmp_path / "boundaries.zip"
    with ZipFile(archive, "w") as zipped:
        for part in tmp_path.glob("eth_adm3.*"):
            zipped.write(part, f"folder/{part.name}")
    rows, _ = read_rows(archive)
    assert sorted(row.woreda_name for row in rows) == ["Alpha", "Beta", "Gamma Town"]


def test_file_without_the_right_columns_says_what_it_found(tmp_path):
    wrong = tmp_path / "wrong.geojson"
    wrong.write_text(FIXTURE.read_text().replace("ADM3_EN", "SOMETHING"))
    with pytest.raises(BoundaryFileError, match="SOMETHING"):
        read_rows(wrong)
    with pytest.raises(CommandError, match="No file at"):
        call_command("load_boundaries", file=tmp_path / "missing.zip")


def test_real_boundaries_replace_the_sample():
    call_command("load_boundaries", sample=True)
    assert all(woreda.is_sample for woreda in Woreda.objects.all())
    load(FIXTURE, source="Real file")
    assert not any(woreda.is_sample for woreda in Woreda.objects.all())
    assert Zone.objects.get().name_en == "Test Zone"


def test_demo_zone_marks_its_woredas_and_leaves_towns_out(three_woredas):
    assert Woreda.objects.active().count() == 3
    assert list(Woreda.objects.for_farmers().values_list("name_en", flat=True)) == ["Alpha", "Beta"]


def test_changing_the_zone_unmarks_the_old_one(three_woredas):
    other = Zone.objects.create(name_en="Other", code="X", region=Region.objects.get())
    Woreda.objects.filter(name_en="Beta").update(zone=other)
    call_command("set_demo_zone", zone="Test Region/Other")
    assert [w.name_en for w in Woreda.objects.active()] == ["Beta"]


def test_unknown_zone_suggests_close_names(three_woredas):
    with pytest.raises(CommandError, match="Did you mean: Test Zone"):
        call_command("set_demo_zone", zone="Tst Zone")


def test_every_demo_woreda_has_its_names_and_is_found_from_its_inner_point(client, settings):
    call_command("load_boundaries", sample=True)
    call_command("set_demo_zone", zone="East Shewa")
    woredas = client.get("/api/woredas").json()
    assert len(woredas) == 13
    assert sum(not woreda["is_town"] for woreda in woredas) == 10
    for woreda in woredas:
        assert woreda["name_am"] and woreda["name_om"], woreda["name_en"]
        found = client.get("/api/locate", {"lat": woreda["lat"], "lon": woreda["lon"]}).json()
        assert found["code"] == woreda["code"]


def test_names_match_other_spellings_and_report_the_rest():
    region = Region.objects.create(name_en="Oromia", code="R")
    zone = Zone.objects.create(name_en="East Shoa", code="Z", region=region)
    assert NAMES_FILE.exists()
    # The names file lists the zone as East Shewa, so another spelling finds nothing.
    assert apply_names(zone) == ["East Shoa"]
    zone.name_en = "East Shewa"
    zone.save()
    rows, _ = read_rows(SAMPLE_FILE)
    for code, name in [("1", "Fantale"), ("2", "ADAA"), ("3", "Nowhere")]:
        Woreda.objects.create(
            name_en=name,
            code=code,
            zone=zone,
            boundary=rows[0].boundary,
            inner_point=rows[0].boundary.point_on_surface,
        )
    assert apply_names(zone) == ["Nowhere"]
    assert Woreda.objects.get(code="1").name_om == "Fantaallee"


def test_api_lists_covered_woredas_or_all(client, three_woredas):
    Woreda.objects.filter(name_en="Alpha").update(is_active=False)
    assert len(client.get("/api/woredas").json()) == 2
    assert len(client.get("/api/woredas?scope=all").json()) == 3


def test_api_gives_one_woreda_with_its_boundary(client, three_woredas):
    body = client.get("/api/woredas/ET990101").json()
    assert (body["name_en"], body["zone"], body["region"]) == ("Alpha", "Test Zone", "Test Region")
    assert body["boundary"]["type"] in ("Polygon", "MultiPolygon")
    assert client.get("/api/woredas/NOPE").status_code == 404


@pytest.mark.parametrize(
    ("lat", "lon", "status"),
    [(8.1, 39.1, 200), (8.0, 39.0, 200), (0, 0, 404), (91, 39, 422), ("x", 39, 422)],
)
def test_locate_finds_the_woreda_or_says_why_not(client, three_woredas, lat, lon, status):
    response = client.get("/api/locate", {"lat": lat, "lon": lon})
    assert response.status_code == status
    if status == 200:
        assert response.json()["name_en"] == "Alpha"


def test_point_uses_longitude_then_latitude(three_woredas):
    assert Woreda.objects.containing(Point(39.1, 8.1, srid=4326)).get().name_en == "Alpha"


def test_admin_searches_woredas_and_draws_the_map(admin_client, three_woredas):
    page = admin_client.get(reverse("admin:geo_woreda_changelist"), {"q": "alph"})
    assert b"Alpha" in page.content
    assert b"Beta" not in page.content
    woreda = Woreda.objects.get(name_en="Alpha")
    page = admin_client.get(reverse("admin:geo_woreda_change", args=[woreda.pk]))
    assert b'<svg class="map"' in page.content
    for name in ("region", "zone", "kebele"):
        assert admin_client.get(reverse(f"admin:geo_{name}_changelist")).status_code == 200


def test_map_escapes_names(three_woredas):
    from geo.svg import Shape, draw

    woreda = Woreda.objects.get(name_en="Alpha")
    drawing = draw([Shape(woreda.boundary, title="<script>", href='/x?"')])
    assert "<script>" not in drawing
    assert "&lt;script&gt;" in drawing


def test_sample_file_says_it_is_not_real():
    assert json.loads(SAMPLE_FILE.read_text())["name"] == "Sample shapes, not real boundaries"
