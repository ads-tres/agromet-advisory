"""Woreda and zone names in Amharic and Afaan Oromo, from data/place_names.csv."""

import csv
import re
from pathlib import Path

from .models import Zone

NAMES_FILE = Path(__file__).parent / "data" / "place_names.csv"


def key(name: str) -> str:
    """Spelling differences that don't matter: capitals, spaces, apostrophes, "town"."""
    name = re.sub(r"\b(town|city|ketema)\b", "", name.lower())
    return re.sub(r"[^a-z]", "", name)


def apply_names(zone: Zone) -> list[str]:
    """Fill in missing names for a zone and its woredas. Returns places still without one."""
    with NAMES_FILE.open(encoding="utf-8", newline="") as file:
        rows = [row for row in csv.DictReader(file) if key(row["zone"]) == key(zone.name_en)]
    known = {}
    for row in rows:
        is_town = row["kind"] == "town"
        for spelling in [row["name_en"], *row["other_spellings"].split("|")]:
            if key(spelling):
                known[(row["kind"] == "zone", is_town, key(spelling))] = row

    missing = []
    places = [(zone, True, False)] + [(w, False, w.is_town) for w in zone.woredas.all()]
    for place, is_zone, is_town in places:
        row = known.get((is_zone, is_town, key(place.name_en)))
        if row:
            place.name_am = place.name_am or row["name_am"]
            place.name_om = place.name_om or row["name_om"]
            place.save(update_fields=["name_am", "name_om"])
        if not (place.name_am and place.name_om):
            missing.append(place.name_en)
    return missing
