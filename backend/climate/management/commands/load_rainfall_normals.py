from django.core.management.base import BaseCommand, CommandError

from climate.chirps import Chirps, ChirpsError
from climate.rainfall import area_box, cache_folder, load_normals
from climate.runs import recorded
from geo.models import Woreda


class Command(BaseCommand):
    help = (
        "Work out the usual rain for each ten-day period from CHIRPS v3. The first run reads "
        "1,080 small pieces of map over the internet. If it stops, run it again: it carries on."
    )

    def add_arguments(self, parser):
        parser.add_argument("--first-year", type=int, default=1991)
        parser.add_argument("--last-year", type=int, default=2020)

    def handle(self, *args, **options):
        woredas = list(Woreda.objects.for_farmers())
        if not woredas:
            raise CommandError("No woredas are covered yet. Run set_demo_zone first.")
        try:
            with recorded("Normal rain") as run:
                saved = load_normals(
                    Chirps(area_box(woredas), cache_folder()),
                    woredas,
                    options["first_year"],
                    options["last_year"],
                    progress=self.stdout.write,
                )
                run.message = f"{saved} normals saved"
        except ChirpsError as error:
            raise CommandError(f"{error}\nRun the command again to carry on.") from error
        if not saved:
            raise CommandError("No CHIRPS files were found. Has the folder layout changed?")
        self.stdout.write(self.style.SUCCESS(f"{saved} normals saved for {len(woredas)} woredas"))
