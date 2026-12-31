"""Read woreda boundaries from GeoJSON or a zipped shapefile and save them."""

import re
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from django.contrib.gis.gdal import DataSource, GDALException
from django.contrib.gis.geos import GeometryCollection, GEOSGeometry, MultiPolygon, Polygon
from django.db import transaction

from .models import SAMPLE_PREFIX, Region, Woreda, Zone

SAMPLE_FILE = Path(__file__).parent / "data" / "sample_zone.geojson"

# Our field, then the column names used by OCHA (new files, older files) and FEWS NET.
COLUMNS = {
    "woreda_code": ("adm3_pcode", "admin3pcod", "fnid"),
    "woreda_name": ("adm3_name", "adm3_en", "admin3name", "admin3"),
    "zone_code": ("adm2_pcode", "admin2pcod"),
    "zone_name": ("adm2_name", "adm2_en", "admin2name", "admin2"),
    "region_code": ("adm1_pcode", "admin1pcod"),
    "region_name": ("adm1_name", "adm1_en", "admin1name", "admin1"),
}
OPTIONAL = {"zone_code", "region_code"}
TOWN = re.compile(r"\b(town|city|ketema)\b", re.IGNORECASE)


class BoundaryFileError(Exception):
    """The file can't be used, with a message that says why."""


@dataclass
class Row:
    woreda_code: str
    woreda_name: str
    zone_name: str
    region_name: str
    boundary: MultiPolygon
    zone_code: str = ""
    region_code: str = ""


@dataclass
class Result:
    created: int = 0
    updated: int = 0
    repaired: int = 0


def match_columns(fields: list[str]) -> dict[str, str] | None:
    """Which column holds which value, or None if one we need is missing."""
    by_lower = {field.lower(): field for field in fields}
    found = {}
    for ours, options in COLUMNS.items():
        column = next((by_lower[option] for option in options if option in by_lower), None)
        if column:
            found[ours] = column
        elif ours not in OPTIONAL:
            return None
    return found


@contextmanager
def _woreda_layer(path: Path):
    """The first layer in the file, or in the zip, that has the woreda columns."""
    with TemporaryDirectory() as folder:
        files = [path]
        if path.suffix.lower() == ".zip":
            with ZipFile(path) as archive:
                archive.extractall(folder)
            wanted = {".geojson", ".json", ".shp"}
            files = sorted(f for f in Path(folder).rglob("*") if f.suffix.lower() in wanted)
        seen = []
        for file in files:
            try:
                layers = list(DataSource(file))
            except GDALException:
                seen.append(f"{file.name}: not readable as map data")
                continue
            for layer in layers:
                columns = match_columns(layer.fields)
                if columns:
                    yield layer, columns
                    return
                seen.append(f"{file.name}: {', '.join(layer.fields) or 'no columns'}")
        raise BoundaryFileError(
            "No layer with region, zone and woreda names and a woreda code. Found:\n  "
            + "\n  ".join(seen or ["nothing that looks like map data"])
        )


def _polygons(geometry: GEOSGeometry) -> Iterator[Polygon]:
    if isinstance(geometry, Polygon):
        yield geometry
    elif isinstance(geometry, GeometryCollection):
        for part in geometry:
            yield from _polygons(part)


def clean_shape(geometry: GEOSGeometry) -> tuple[MultiPolygon, bool]:
    """A valid multipolygon, and whether it had to be repaired."""
    broken = not geometry.valid
    if broken:
        geometry = geometry.make_valid()
    polygons = [polygon for polygon in _polygons(geometry) if polygon.area > 0]
    if not polygons:
        raise BoundaryFileError("A shape has no area, even after repair.")
    return MultiPolygon(polygons, srid=4326), broken


def read_rows(path: Path) -> tuple[list[Row], int]:
    """Every woreda in the file, and how many shapes were repaired."""
    if not path.exists():
        raise BoundaryFileError(f"No file at {path}")
    rows, repaired = [], 0
    with _woreda_layer(path) as (layer, columns):
        for feature in layer:
            values = {ours: str(feature.get(column) or "") for ours, column in columns.items()}
            if not values["woreda_code"] or not values["woreda_name"]:
                continue
            shape = feature.geom.clone()
            if layer.srs and layer.srs.srid not in (None, 4326):
                shape.transform(4326)
            shape.set_3d(False)
            boundary, was_broken = clean_shape(GEOSGeometry(shape.wkb, srid=4326))
            repaired += was_broken
            rows.append(Row(**{k: v.strip() for k, v in values.items()}, boundary=boundary))
    if not rows:
        raise BoundaryFileError(f"{path.name} has the right columns but no woredas.")
    return rows, repaired


@transaction.atomic
def save_rows(rows: list[Row], source: str, source_date: date | None = None) -> Result:
    """Add or update places by official code.

    Translated names and the "covered" mark are kept. Loading real boundaries
    removes the made-up sample places first.
    """
    if not any(row.woreda_code.startswith(SAMPLE_PREFIX) for row in rows):
        for model in (Woreda, Zone, Region):
            model.objects.filter(code__startswith=SAMPLE_PREFIX).delete()

    zones = {}
    for row in rows:
        region_code = row.region_code or row.region_name
        zone_code = row.zone_code or f"{region_code}/{row.zone_name}"
        if zone_code not in zones:
            region, _ = Region.objects.update_or_create(
                code=region_code, defaults={"name_en": row.region_name}
            )
            zones[zone_code], _ = Zone.objects.update_or_create(
                code=zone_code, defaults={"name_en": row.zone_name, "region": region}
            )
        row.zone_code = zone_code

    known = set(Woreda.objects.values_list("code", flat=True))
    unique = {row.woreda_code: row for row in rows}
    Woreda.objects.bulk_create(
        [
            Woreda(
                code=row.woreda_code,
                name_en=row.woreda_name,
                zone=zones[row.zone_code],
                boundary=row.boundary,
                inner_point=row.boundary.point_on_surface,
                is_town=bool(TOWN.search(row.woreda_name)),
                source=source,
                source_date=source_date,
            )
            for row in unique.values()
        ],
        update_conflicts=True,
        unique_fields=["code"],
        update_fields=[
            "name_en",
            "zone",
            "boundary",
            "inner_point",
            "is_town",
            "source",
            "source_date",
        ],
        batch_size=200,
    )
    created = len(unique.keys() - known)
    return Result(created=created, updated=len(unique) - created)


def load(path: Path, source: str, source_date: date | None = None) -> Result:
    rows, repaired = read_rows(path)
    result = save_rows(rows, source, source_date)
    result.repaired = repaired
    return result
