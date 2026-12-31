"""Draw boundaries as a small SVG, with no map tiles and nothing from other sites."""

from collections.abc import Iterable
from dataclasses import dataclass
from math import cos, radians

from django.contrib.gis.geos import GEOSGeometry, MultiPolygon, Polygon
from django.utils.html import format_html, format_html_join
from django.utils.safestring import SafeString


@dataclass
class Shape:
    geometry: GEOSGeometry
    title: str = ""
    css_class: str = "area"
    href: str = ""


def _path(geometry: GEOSGeometry, x, y) -> str:
    polygons = [geometry] if isinstance(geometry, Polygon) else geometry
    rings = (ring for polygon in polygons for ring in polygon)
    return "".join(
        "M" + "L".join(f"{x(point[0]):.1f} {y(point[1]):.1f}" for point in ring.coords[:-1]) + "Z"
        for ring in rings
    )


def draw(shapes: Iterable[Shape], width: int = 320, label: str = "Map") -> SafeString:
    """An SVG of the shapes, fitted to the width and simplified to what the eye can see."""
    shapes = list(shapes)
    if not shapes:
        return SafeString("")
    boxes = [shape.geometry.extent for shape in shapes]
    west, south = min(b[0] for b in boxes), min(b[1] for b in boxes)
    east, north = max(b[2] for b in boxes), max(b[3] for b in boxes)
    squeeze = cos(radians((south + north) / 2))  # a degree of longitude is shorter than latitude
    scale = (width - 4) / max((east - west) * squeeze, 1e-9)
    height = round((north - south) * scale) + 4

    def x(longitude: float) -> float:
        return 2 + (longitude - west) * squeeze * scale

    def y(latitude: float) -> float:
        return 2 + (north - latitude) * scale

    def area(shape: Shape) -> SafeString:
        simple = shape.geometry.simplify(0.7 / scale, preserve_topology=True)
        if not isinstance(simple, Polygon | MultiPolygon) or simple.empty:
            simple = shape.geometry
        path = format_html(
            '<path class="{}" d="{}"><title>{}</title></path>',
            shape.css_class,
            _path(simple, x, y),
            shape.title,
        )
        return format_html('<a href="{}">{}</a>', shape.href, path) if shape.href else path

    return format_html(
        '<svg class="map" viewBox="0 0 {} {}" width="{}" role="img" aria-label="{}" '
        'fill="#dfe9d8" stroke="#4b6043" stroke-width="1" stroke-linejoin="round">{}</svg>',
        width,
        height,
        width,
        label,
        format_html_join("", "{}", ((area(shape),) for shape in shapes)),
    )
