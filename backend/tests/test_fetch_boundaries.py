"""The boundary download script, with made-up websites."""

import importlib.util
import io
import json
import urllib.error
from pathlib import Path

import pytest
from django.conf import settings

SCRIPT = settings.DATA_DIR / "fetch_boundaries.py"


@pytest.fixture
def script(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("fetch_boundaries", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module.time, "sleep", lambda seconds: None)
    (tmp_path / "README.md").write_text(
        f"# Data\n\n{module.START}\nold note\n{module.END}\n\nafter\n"
    )
    return module


def answer(script, monkeypatch, pages: dict[str, bytes]) -> list[str]:
    asked = []

    def open_url(url):
        asked.append(url)
        if url not in pages:
            raise urllib.error.URLError("blocked")
        return io.BytesIO(pages[url])

    monkeypatch.setattr(script, "open_url", open_url)
    return asked


OCHA = {
    "result": {
        "license_title": "Creative Commons",
        "dataset_date": "[2024-12-01T00:00:00 TO 2024-12-31T23:59:59]",
        "resources": [
            {"format": "XLSX", "url": "https://x.test/list.xlsx"},
            {"format": "SHP", "url": "https://x.test/shp.zip"},
            {"format": "GeoJSON", "url": "https://x.test/a/eth%20adm.geojson.zip"},
        ],
    }
}


def test_takes_ochas_geojson_and_records_where_it_came_from(script, monkeypatch, tmp_path):
    url = "https://x.test/a/eth%20adm.geojson.zip"
    answer(script, monkeypatch, {script.OCHA_API: json.dumps(OCHA).encode(), url: b"map"})
    assert script.main(tmp_path) == 0
    folder = tmp_path / "raw" / "boundaries"
    note = json.loads((folder / "SOURCE.json").read_text())
    assert (folder / note["file"]).read_bytes() == b"map"
    assert note["date"] == "2024-12-01"
    readme = (tmp_path / "README.md").read_text()
    assert "Creative Commons" in readme
    assert "old note" not in readme
    assert readme.endswith("after\n")


def test_in_docker_it_saves_elsewhere_and_says_what_it_could_not_write(
    script, monkeypatch, tmp_path, capsys
):
    """On Linux, the project's folder belongs to someone else than the user in the container."""
    url, write = "https://x.test/a/eth%20adm.geojson.zip", Path.write_text

    def not_the_readme(path, *args, **details):
        if path.name == "README.md":
            raise PermissionError(path)
        return write(path, *args, **details)

    monkeypatch.setattr(Path, "write_text", not_the_readme)
    answer(script, monkeypatch, {script.OCHA_API: json.dumps(OCHA).encode(), url: b"map"})
    assert script.main(tmp_path, downloads=tmp_path / "downloads") == 0
    said = capsys.readouterr().out
    saved = next((tmp_path / "downloads" / "boundaries").glob("*.zip"))
    assert f"load_boundaries --file {saved}" in said
    assert "Please add this to data/README.md" in said
    assert "OCHA COD-AB for Ethiopia" in said
    assert not (tmp_path / "raw").exists()


def test_falls_back_to_fews_net(script, monkeypatch, tmp_path):
    page = b'<a href="/files/ET_Admin3.zip">Download</a>'
    answer(
        script,
        monkeypatch,
        {script.FEWS_PAGE: page, "https://fews.net/files/ET_Admin3.zip": b"old map"},
    )
    assert script.main(tmp_path) == 0
    assert (tmp_path / "raw/boundaries/ET_Admin3.zip").read_bytes() == b"old map"
    assert "FEWS NET" in (tmp_path / "README.md").read_text()


def test_says_what_to_do_when_both_are_blocked(script, monkeypatch, tmp_path, capsys):
    answer(script, monkeypatch, {})
    assert script.main(tmp_path) == 1
    message = capsys.readouterr().err
    assert script.OCHA_PAGE in message
    assert "old note" in (tmp_path / "README.md").read_text()


def test_refuses_an_insecure_address(script):
    with pytest.raises(ValueError, match="Not a secure address"):
        script.open_url("http://x.test/file.zip")
