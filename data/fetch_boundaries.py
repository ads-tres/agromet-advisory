"""Download Ethiopia's woreda boundaries into data/raw/boundaries/, or DOWNLOAD_DIR in Docker.

Usage:  python data/fetch_boundaries.py
Then:   python manage.py load_boundaries --file <the path it prints>

Tries OCHA's official set first, then the older FEWS NET file. Needs nothing
but Python, and writes the source, date and licence into data/README.md.
"""

import json
import os
import re
import shutil
import sys
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
from urllib.parse import urljoin, urlparse

HERE = Path(__file__).resolve().parent
OCHA_API = "https://data.humdata.org/api/3/action/package_show?id=cod-ab-eth"
OCHA_PAGE = "https://data.humdata.org/dataset/cod-ab-eth"
FEWS_PAGE = "https://fews.net/ethiopia-admin-3-january-2020"
FORMATS = ("GEOJSON", "SHP")
START, END = "<!-- boundaries:start -->", "<!-- boundaries:end -->"


@dataclass
class Download:
    source: str
    page: str
    url: str
    date: str  # of the boundaries, YYYY-MM-DD
    licence: str
    file: str = ""
    downloaded: str = ""


def open_url(url: str):
    if urlparse(url).scheme != "https":
        raise ValueError(f"Not a secure address: {url}")
    request = urllib.request.Request(url, headers={"User-Agent": "agromet-advisory"})  # noqa: S310
    return urllib.request.urlopen(request, timeout=60)  # noqa: S310


def find_ocha() -> Download:
    with open_url(OCHA_API) as response:
        dataset = json.load(response)["result"]
    options = [
        (FORMATS.index(resource["format"].upper()), resource)
        for resource in dataset["resources"]
        if resource.get("format", "").upper() in FORMATS
    ]
    if not options:
        raise ValueError("OCHA's dataset has no GeoJSON or shapefile")
    _, chosen = min(options, key=lambda option: option[0])
    found = re.search(r"\d{4}-\d{2}-\d{2}", dataset.get("dataset_date", ""))
    return Download(
        source="OCHA COD-AB for Ethiopia",
        page=OCHA_PAGE,
        url=chosen.get("download_url") or chosen["url"],
        date=found.group() if found else "",
        licence=dataset.get("license_title") or "see the source page",
    )


def find_fews() -> Download:
    with open_url(FEWS_PAGE) as response:
        page = response.read().decode("utf-8", errors="replace")
    link = re.search(r'href="([^"]+\.zip[^"]*)"', page)
    if not link:
        raise ValueError("No zip file on the FEWS NET page")
    return Download(
        source="FEWS NET Ethiopia Admin 3",
        page=FEWS_PAGE,
        url=urljoin(FEWS_PAGE, link.group(1).replace("&amp;", "&")),
        date="2020-01-01",
        licence="see the source page",
    )


def save(url: str, folder: Path, attempts: int = 3) -> Path:
    name = re.sub(r"[^A-Za-z0-9._-]", "_", Path(urlparse(url).path).name) or "boundaries.zip"
    target = folder / name
    part = target.with_name(target.name + ".part")
    for attempt in range(1, attempts + 1):
        try:
            with open_url(url) as response, part.open("wb") as file:
                shutil.copyfileobj(response, file)
            return part.replace(target)
        except OSError:
            if attempt == attempts:
                raise
            time.sleep(2 * attempt)
    raise AssertionError("unreachable")


def write_readme(download: Download, readme: Path) -> None:
    note = (
        f"{START}\n"
        f"- **Woreda boundaries:** [{download.source}]({download.page}), "
        f"dated {download.date or 'unknown'}. Licence: {download.licence}. "
        f"Downloaded {download.downloaded} as `{download.file}`.\n"
        f"{END}"
    )
    text = readme.read_text(encoding="utf-8")
    if START in text and END in text:
        before, rest = text.split(START, 1)
        text = before + note + rest.split(END, 1)[1]
    else:
        text = text.rstrip() + "\n\n" + note + "\n"
    try:
        readme.write_text(text, encoding="utf-8")
    except PermissionError:  # in Docker on Linux, the project belongs to someone else
        print(f"Please add this to data/README.md, which can't be changed from here:\n{note}")


def main(data_folder: Path = HERE, downloads: Path | None = None) -> int:
    folder = (downloads or data_folder / "raw") / "boundaries"
    folder.mkdir(parents=True, exist_ok=True)
    for find in (find_ocha, find_fews):
        name = find.__name__.removeprefix("find_").upper()
        try:
            download = find()
            print(f"{name}: downloading {download.url}")
            path = save(download.url, folder)
        except (OSError, ValueError, KeyError) as error:
            address = getattr(error, "url", "") or getattr(error, "filename", "") or ""
            print(f"{name}: failed: {error} {address}".rstrip(), file=sys.stderr)
            continue
        download.file = path.name
        download.downloaded = date.today().isoformat()
        (folder / "SOURCE.json").write_text(json.dumps(asdict(download), indent=2) + "\n")
        write_readme(download, data_folder / "README.md")
        print(f"Saved {path}\nNext: python manage.py load_boundaries --file {path}")
        return 0
    print(
        "\nNothing downloaded. If the network blocks these sites, open either page in a "
        f"browser, save the file and run load_boundaries on it:\n  {OCHA_PAGE}\n  {FEWS_PAGE}",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    elsewhere = os.environ.get("DOWNLOAD_DIR")
    sys.exit(main(downloads=Path(elsewhere) if elsewhere else None))
