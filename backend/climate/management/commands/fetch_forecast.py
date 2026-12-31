import httpx
from django.core.management.base import BaseCommand, CommandError

from climate.forecasts import SOURCES, NotConnected
from climate.tasks import fetch_forecast


class Command(BaseCommand):
    help = "Fetch and save today's forecast now, without waiting for the schedule."

    def add_arguments(self, parser):
        parser.add_argument("--source", choices=SOURCES, help="Default: FORECAST_SOURCE")

    def handle(self, *args, **options):
        try:
            saved = fetch_forecast.run(options["source"])
        except (NotConnected, httpx.HTTPError) as error:
            raise CommandError(str(error)) from error
        self.stdout.write(self.style.SUCCESS(f"{saved} forecast days saved"))
