import csv
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import transaction

from advisories.languages import LANGUAGES
from advisories.models import MessageText

FILE = Path(__file__).resolve().parents[2] / "data" / "message_texts.csv"


class Command(BaseCommand):
    help = "Load the draft message texts. Texts that are already there are never changed."

    @transaction.atomic
    def handle(self, *args, **options):
        added = kept = 0
        with FILE.open(encoding="utf-8", newline="") as file:
            for row in csv.DictReader(file):
                for language in LANGUAGES:
                    if MessageText.objects.filter(
                        kind=row["kind"], key=row["key"], language=language
                    ).exists():
                        kept += 1
                        continue
                    text = MessageText(
                        kind=row["kind"],
                        key=row["key"],
                        language=language,
                        text=row[language],
                        meaning=row["meaning"],
                        source=row["source"],
                        source_url=row["source_url"],
                    )
                    text.full_clean()
                    text.save()
                    added += 1
        self.stdout.write(self.style.SUCCESS(f"{added} texts added, {kept} already there"))
