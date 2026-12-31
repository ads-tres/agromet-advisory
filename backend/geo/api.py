import json
from typing import Annotated, Literal

from django.contrib.gis.geos import Point
from django.shortcuts import get_object_or_404
from ninja import Query, Router, Schema, Status

from .models import Woreda

router = Router(tags=["places"])

# About 300 metres: small enough to look right on a phone, light enough to load there.
SIMPLIFY_DEGREES = 0.003


class WoredaOut(Schema):
    code: str
    name_en: str
    name_am: str
    name_om: str
    zone: str
    region: str
    is_town: bool
    is_sample: bool
    lat: float
    lon: float

    @staticmethod
    def resolve_zone(woreda):
        return woreda.zone.name_en

    @staticmethod
    def resolve_region(woreda):
        return woreda.zone.region.name_en

    @staticmethod
    def resolve_lat(woreda):
        return round(woreda.inner_point.y, 5)

    @staticmethod
    def resolve_lon(woreda):
        return round(woreda.inner_point.x, 5)


class WoredaDetailOut(WoredaOut):
    source: str
    boundary: dict

    @staticmethod
    def resolve_boundary(woreda):
        shape = woreda.boundary.simplify(SIMPLIFY_DEGREES, preserve_topology=True)
        return json.loads(shape.geojson)


class Message(Schema):
    detail: str


def _woredas():
    return Woreda.objects.select_related("zone__region")


@router.get("/woredas", response=list[WoredaOut])
def list_woredas(request, scope: Literal["covered", "all"] = "covered"):
    """Woredas covered by the service, or every woreda in the country with scope=all."""
    woredas = _woredas().defer("boundary")
    return woredas if scope == "all" else woredas.active()


@router.get("/woredas/{code}", response=WoredaDetailOut)
def get_woreda(request, code: str):
    """One woreda with a simplified boundary as GeoJSON."""
    return get_object_or_404(_woredas(), code=code)


@router.get("/locate", response={200: WoredaOut, 404: Message})
def locate(
    request,
    lat: Annotated[float, Query(ge=-90, le=90)],
    lon: Annotated[float, Query(ge=-180, le=180)],
):
    """Which woreda a point is in."""
    woreda = _woredas().defer("boundary").containing(Point(lon, lat, srid=4326)).first()
    return woreda or Status(404, {"detail": "No woreda at this point."})
