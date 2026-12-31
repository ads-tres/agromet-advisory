"""Read CHIRPS v3 rainfall for one zone, without downloading whole files.

CHIRPS v3 comes from the Climate Hazards Center, UC Santa Barbara (CC BY 4.0,
doi:10.15780/G2JQ0P). Its product page names the folders but not the files, so
this looks at the folder listings to find them.
"""

import os
import re
import time
from collections.abc import Callable
from datetime import date
from pathlib import Path

import httpx
from django.contrib.gis.gdal import GDALException

from .grid import Box, Grid, read_window

SOURCE = "CHIRPS v3"
ROOT = "https://data.chc.ucsb.edu/products/CHIRPS/v3.0/"
# Which folder to enter first when there's a choice.
PREFERRED = ("africa", "global", "cogs", "cog", "tifs", "tif", "sat", "rnl")
LINK = re.compile(r'href="([^"?/][^"?]*)"', re.IGNORECASE)

# Read only what's needed over the network, and don't give up at the first hiccup.
GDAL_NETWORK_SETTINGS = {
    "GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR",
    "GDAL_HTTP_TIMEOUT": "60",
    "GDAL_HTTP_MAX_RETRY": "4",
    "GDAL_HTTP_RETRY_DELAY": "3",
}


class ChirpsError(Exception):
    """CHIRPS can't be reached or read."""


def _remote(url: str) -> str:
    for name, value in GDAL_NETWORK_SETTINGS.items():
        os.environ.setdefault(name, value)
    return f"/vsicurl/{url}"


class Chirps:
    """Finds and reads files, and keeps the piece it has read in `cache`."""

    def __init__(
        self,
        box: Box,
        cache: Path,
        client: httpx.Client | None = None,
        locate: Callable[[str], str] = _remote,
        root: str = ROOT,
    ):
        self.box = box
        self.cache = cache / "_".join(f"{edge:.2f}" for edge in box)
        self.client = client or httpx.Client(
            timeout=60, follow_redirects=True, transport=httpx.HTTPTransport(retries=4)
        )
        self.locate = locate
        self.root = root
        self._listings: dict[str, tuple[list[str], list[str]]] = {}

    def dekad(self, year: int, month: int, dekad: int) -> Grid | None:
        """Rain in one ten-day period, or None if there's no file for it."""
        name = rf"{year}[._-]{month:02d}[._-]{dekad}"
        return self._read(f"dekads-{year}-{month:02d}-{dekad}", ["dekads/"], name, year)

    def day(self, day: date) -> tuple[Grid, bool] | None:
        """Rain on one day and whether it's preliminary, or None if it's not published yet."""
        name = rf"{day.year}[._-]?{day.month:02d}[._-]?{day.day:02d}"
        final = self._read(f"daily-{day}", ["daily/final/"], name, day.year)
        if final:
            return final, False
        early = self._read(f"daily-{day}-prelim", ["daily/prelim/"], name, day.year)
        return (early, True) if early else None

    def _read(self, key: str, folders: list[str], name: str, year: int) -> Grid | None:
        saved = self.cache / f"{key}.json"
        if saved.exists():
            return Grid.load(saved)
        pattern = re.compile(rf"(?<!\d){name}\.(cog|tif)$")
        url = next(
            (u for f in folders if (u := self._find(self.root + f, pattern, year))),
            None,
        )
        if url is None:
            return None
        grid = self._open(url)
        grid.save(saved)
        return grid

    def _open(self, url: str, attempts: int = 3) -> Grid:
        for attempt in range(1, attempts + 1):
            try:
                return read_window(self.locate(url), self.box)
            except GDALException as error:
                if attempt == attempts:
                    raise ChirpsError(f"Can't read {url}: {error}") from error
                time.sleep(3 * attempt)
        raise AssertionError("unreachable")

    def _find(self, url: str, pattern: re.Pattern, year: int, depth: int = 5) -> str | None:
        files, folders = self._listing(url)
        match = next((name for name in files if pattern.search(name)), None)
        if match:
            return url + match
        if depth:
            for folder in (str(year), *PREFERRED):
                if folder in folders:
                    found = self._find(f"{url}{folder}/", pattern, year, depth - 1)
                    if found:
                        return found
        return None

    def _listing(self, url: str) -> tuple[list[str], list[str]]:
        """(files, folders) in a web folder. An address that doesn't exist counts as empty."""
        if url not in self._listings:
            try:
                response = self.client.get(url)
                if response.status_code == 404:
                    self._listings[url] = ([], [])
                    return self._listings[url]
                response.raise_for_status()
            except httpx.HTTPError as error:
                raise ChirpsError(f"Can't open {url}: {error}") from error
            links = LINK.findall(response.text)
            self._listings[url] = (
                [link for link in links if not link.endswith("/")],
                [link.rstrip("/") for link in links if link.endswith("/")],
            )
        return self._listings[url]
