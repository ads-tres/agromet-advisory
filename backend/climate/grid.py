"""A small piece of a rainfall map, and its average over a woreda."""

import json
from dataclasses import asdict, dataclass
from math import ceil, floor
from pathlib import Path

from django.contrib.gis.gdal import GDALRaster
from django.contrib.gis.geos import MultiPolygon, Polygon

Box = tuple[float, float, float, float]  # west, south, east, north


@dataclass
class Grid:
    west: float
    north: float
    cell: float  # size of a cell in degrees
    rows: list[list[float | None]]  # from north to south; None where there's no data

    def cell_box(self, row: int, column: int) -> Box:
        west = self.west + column * self.cell
        north = self.north - row * self.cell
        return west, north - self.cell, west + self.cell, north

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_name(path.name + ".part")
        part.write_text(json.dumps(asdict(self), separators=(",", ":")))
        part.replace(path)

    @classmethod
    def load(cls, path: Path) -> "Grid":
        return cls(**json.loads(path.read_text()))


def read_window(source: str | Path, box: Box) -> Grid:
    """Read only the cells that touch the box, from a file or a web address."""
    raster = GDALRaster(str(source))
    left, top = raster.origin
    cell, _ = raster.scale
    west, south, east, north = box
    # Move the edges a hair inwards, so a box that ends on a cell edge stops there.
    nudge = cell * 1e-6
    first_column = max(floor((west + nudge - left) / cell), 0)
    last_column = min(ceil((east - nudge - left) / cell), raster.width)
    first_row = max(floor((top - north + nudge) / cell), 0)
    last_row = min(ceil((top - south - nudge) / cell), raster.height)
    width, height = last_column - first_column, last_row - first_row
    if width <= 0 or height <= 0:
        raise ValueError(f"{source} doesn't cover the area {box}")

    band = raster.bands[0]
    data = band.data(offset=(first_column, first_row), size=(width, height))
    values = data.flatten().tolist() if hasattr(data, "flatten") else list(data)
    empty = band.nodata_value
    clean = [None if v == empty or v != v or v < 0 else round(v, 3) for v in values]
    return Grid(
        west=left + first_column * cell,
        north=top - first_row * cell,
        cell=cell,
        rows=[clean[i * width : (i + 1) * width] for i in range(height)],
    )


Weights = dict[tuple[int, int], float]


def weights(boundary: MultiPolygon, grid: Grid) -> Weights:
    """For each cell that touches the boundary, how much of the cell lies inside it (0 to 1)."""
    west, south, east, north = boundary.extent
    shape = boundary.prepared
    found = {}
    for row, values in enumerate(grid.rows):
        for column in range(len(values)):
            box = grid.cell_box(row, column)
            if box[2] <= west or box[0] >= east or box[3] <= south or box[1] >= north:
                continue
            square = Polygon.from_bbox(box)
            square.srid = 4326
            if shape.contains(square):
                found[row, column] = 1.0
            elif shape.intersects(square):
                share = boundary.intersection(square).area / square.area
                if share > 0:
                    found[row, column] = share
    return found


def average(grid: Grid, cells: Weights) -> float | None:
    """The mean over the cells, each counted by its share. None if there's no data at all."""
    pairs = [(grid.rows[row][column], share) for (row, column), share in cells.items()]
    pairs = [(value, share) for value, share in pairs if value is not None]
    total = sum(share for _, share in pairs)
    return sum(value * share for value, share in pairs) / total if total else None
