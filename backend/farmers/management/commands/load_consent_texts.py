import csv
from pathlib import Path

from django.core.management.base import BaseCommand

from farmers.models import ConsentText

FILE = Path(__file__).resolve().parents[2] / "data" / "consent_texts.csv"


class Command(BaseCommand):
    help = "Load the draft consent texts. A changed text is added as a new version."

    def handle(self, *args, **options):
        added = 0
        with FILE.open(encoding="utf-8", newline="") as file:
            for row in csv.DictReader(file):
                newest = ConsentText.objects.filter(language=row["language"]).first()
                if newest and newest.text == row["text"]:
                    continue
                if newest and newest.checked_by:
                    continue  # never replace a text that a lawyer has checked
                ConsentText.objects.create(
                    language=row["language"],
                    version=newest.version + 1 if newest else 1,
                    text=row["text"],
                )
                added += 1
        self.stdout.write(self.style.SUCCESS(f"{added} consent texts added"))
