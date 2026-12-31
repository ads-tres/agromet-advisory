"""What the bot says, in English, Amharic and Afaan Oromo. The last two are drafts."""

import csv
from functools import cache
from pathlib import Path

FILE = Path(__file__).parent / "data" / "bot_texts.csv"


@cache
def all_texts() -> dict[str, dict[str, str]]:
    with FILE.open(encoding="utf-8", newline="") as file:
        return {row["key"]: row for row in csv.DictReader(file)}


def say(key: str, language: str, **values: str) -> str:
    text = all_texts()[key][language]
    for name, value in values.items():
        text = text.replace(f"{{{name}}}", str(value))
    return text
