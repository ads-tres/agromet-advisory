import csv
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from advisories.models import Crop, CropWindow
from geo.models import Zone

FILE = Path(__file__).resolve().parents[2] / "data" / "sample_crop_calendar.csv"
SOURCE = "Sample, not approved"


class Command(BaseCommand):
    help = "Load rough planting and harvest times, until the agriculture office gives real ones."

    @transaction.atomic
    def handle(self, *args, **options):
        zones = list(Zone.objects.filter(woredas__is_active=True).distinct())
        if not zones:
            raise CommandError("No zone is covered yet. Run set_demo_zone first.")
        with FILE.open(encoding="utf-8", newline="") as file:
            rows = list(csv.DictReader(file))
        kept = 0
        for zone in zones:
            for row in rows:
                crop, _ = Crop.objects.get_or_create(
                    name_en=row["crop"],
                    defaults={"name_am": row["name_am"], "name_om": row["name_om"]},
                )
                (start_month, start_day), (end_month, end_day) = (
                    map(int, row[edge].split("-")) for edge in ("start", "end")
                )
                _, created = CropWindow.objects.get_or_create(
                    zone=zone,
                    crop=crop,
                    stage=row["stage"],
                    defaults={
                        "start_month": start_month,
                        "start_day": start_day,
                        "end_month": end_month,
                        "end_day": end_day,
                        "source": SOURCE,
                    },
                )
                kept += not created
        self.stdout.write(
            self.style.SUCCESS(f"Sample crop calendar loaded for {', '.join(map(str, zones))}")
        )
        if kept:
            self.stdout.write(f"{kept} dates were already there and were left as they are.")
