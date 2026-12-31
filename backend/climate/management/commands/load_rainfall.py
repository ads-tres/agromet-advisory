from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError

from climate.chirps import Chirps, ChirpsError
from climate.rainfall import area_box, cache_folder, load_rainfall
from climate.runs import recorded
from config.clock import today
from geo.models import Woreda


class Command(BaseCommand):
    help = "Load daily rain from CHIRPS v3. If it stops, run it again: it carries on."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=400, help="How many days back. Default 400")

    def handle(self, *args, **options):
        woredas = list(Woreda.objects.for_farmers())
        if not woredas:
            raise CommandError("No woredas are covered yet. Run set_demo_zone first.")
        end = today() - timedelta(days=1)
        start = end - timedelta(days=options["days"] - 1)
        try:
            with recorded("Rainfall") as run:
                missing = load_rainfall(
                    Chirps(area_box(woredas), cache_folder()),
                    woredas,
                    start,
                    end,
                    progress=self.stdout.write,
                )
                run.message = f"{start} to {end}, {len(missing)} days not published yet"
        except ChirpsError as error:
            raise CommandError(f"{error}\nRun the command again to carry on.") from error
        if len(missing) == options["days"]:
            raise CommandError("No CHIRPS files were found. Has the folder layout changed?")
        self.stdout.write(self.style.SUCCESS(f"Rain from {start} to {end} is loaded."))
        if missing:
            self.stdout.write(f"Not published yet: {len(missing)} days, from {missing[0]}")
