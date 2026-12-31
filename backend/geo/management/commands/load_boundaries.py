import json
from datetime import date
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db.models import ProtectedError

from geo.boundaries import SAMPLE_FILE, BoundaryFileError, load


class Command(BaseCommand):
    help = "Load woreda boundaries from GeoJSON or a zipped shapefile. Safe to run again."

    def add_arguments(self, parser):
        what = parser.add_mutually_exclusive_group(required=True)
        what.add_argument("--file", type=Path, help="GeoJSON, .shp, or a .zip of either")
        what.add_argument(
            "--sample", action="store_true", help="Use made-up shapes named after East Shewa"
        )
        parser.add_argument("--source", help="Where the file came from")
        parser.add_argument("--source-date", type=date.fromisoformat, help="YYYY-MM-DD")

    def handle(self, *args, **options):
        path = SAMPLE_FILE if options["sample"] else options["file"]
        details = self._details(path, options)
        try:
            result = load(path, **details)
        except BoundaryFileError as error:
            raise CommandError(str(error)) from error
        except ProtectedError as error:
            raise CommandError(
                "The made-up sample woredas are still in use, so the real ones can't replace "
                "them. Delete the demo farmers and weather first, or start from an empty database."
            ) from error
        self.stdout.write(
            self.style.SUCCESS(
                f"{result.created} woredas added, {result.updated} updated, "
                f"{result.repaired} broken shapes repaired. Source: {details['source']}"
            )
        )

    @staticmethod
    def _details(path: Path, options) -> dict:
        """Source and date: from the options, or the note the download script leaves."""
        note = {}
        note_file = path.with_name("SOURCE.json")
        if options["sample"]:
            note = {"source": "Sample shapes, not real boundaries"}
        elif note_file.exists():
            note = json.loads(note_file.read_text(encoding="utf-8"))
        day = options["source_date"] or (
            date.fromisoformat(note["date"]) if note.get("date") else None
        )
        return {"source": options["source"] or note.get("source") or path.name, "source_date": day}
