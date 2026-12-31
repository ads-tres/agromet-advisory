"""Read a list of farmers from a CSV file, and say what's wrong row by row."""

import csv
from collections.abc import Iterable
from dataclasses import dataclass, field

from advisories.languages import AMHARIC, OROMO
from geo.models import Woreda

from .models import Consent, Farmer
from .phones import InvalidPhone
from .services import NewFarmer, NotRegistered, register

COLUMNS = ["phone", "name", "language", "woreda", "kebele", "gender", "youth", "consent"]
NEEDED = ["phone", "language", "woreda", "kebele", "consent"]
MOST_ROWS = 5000

LANGUAGE_WORDS = {
    **dict.fromkeys(["am", "amharic", "አማርኛ"], AMHARIC),
    **dict.fromkeys(["om", "oromo", "oromiffa", "afaan oromo", "afaan oromoo"], OROMO),
}
GENDER_WORDS = {
    "": "",
    **dict.fromkeys(["f", "female", "woman"], Farmer.Gender.WOMAN),
    **dict.fromkeys(["m", "male", "man"], Farmer.Gender.MAN),
}
YES_NO = {"": None, "yes": True, "y": True, "1": True, "no": False, "n": False, "0": False}


class BadFile(Exception):
    """The file can't be read at all."""


@dataclass
class Report:
    saved: int = 0
    problems: list[tuple[int, str]] = field(default_factory=list)  # row number, what's wrong


def import_farmers(content: bytes, woredas: Iterable[Woreda], user) -> Report:
    """Save the good rows. Rows with a problem are left out and reported."""
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise BadFile('Save the file as "CSV UTF-8" and try again.') from error
    reader = csv.DictReader(text.splitlines())
    headings = [(name or "").strip().lower() for name in reader.fieldnames or []]
    if missing := [name for name in NEEDED if name not in headings]:
        raise BadFile(f"These columns are missing: {', '.join(missing)}.")
    reader.fieldnames = headings

    by_name = {woreda.name_en.lower(): woreda for woreda in woredas}
    report = Report()
    # Row 1 is the heading, so the first farmer is in row 2, as in a spreadsheet.
    for number, row in enumerate(reader, 2):
        if number > MOST_ROWS + 1:
            report.problems.append((number, f"Only the first {MOST_ROWS} rows were read."))
            break
        values = {name: (row.get(name) or "").strip() for name in COLUMNS}
        if not any(values.values()):
            continue
        try:
            register(_farmer(values, by_name), Consent.How.IMPORT, user)
            report.saved += 1
        except (InvalidPhone, NotRegistered) as problem:
            report.problems.append((number, str(problem)))
    return report


def _farmer(values: dict[str, str], woredas: dict[str, Woreda]) -> NewFarmer:
    def pick(name: str, words: dict, hint: str):
        value = values[name].lower()
        if value not in words:
            raise NotRegistered(f"{name.capitalize()}: use {hint}.")
        return words[value]

    if YES_NO.get(values["consent"].lower()) is not True:
        raise NotRegistered("This farmer hasn't agreed. The consent column must say yes.")
    woreda = woredas.get(values["woreda"].lower())
    if woreda is None:
        raise NotRegistered("This woreda isn't one of yours, or it's spelled differently.")
    return NewFarmer(
        phone=values["phone"],
        name=values["name"],
        language=pick("language", LANGUAGE_WORDS, "Amharic or Oromo"),
        woreda=woreda,
        kebele=values["kebele"],
        gender=pick("gender", GENDER_WORDS, "woman, man or nothing"),
        is_youth=pick("youth", YES_NO, "yes, no or nothing"),
    )
