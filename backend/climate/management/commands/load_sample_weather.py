from django.core.management.base import BaseCommand, CommandError

from climate.forecasts import get_source, save_forecast
from climate.models import SAMPLE, ForecastDay, RainfallDay, RainfallNormal
from climate.sample import load_sample_weather
from config.clock import today
from geo.models import Woreda


class Command(BaseCommand):
    help = "Load made-up weather, for a demo without internet. Refuses to mix with real data."

    def handle(self, *args, **options):
        woredas = list(Woreda.objects.for_farmers().select_related("zone"))
        if not woredas:
            raise CommandError("No woredas are covered yet. Run set_demo_zone first.")
        for model in (RainfallDay, RainfallNormal, ForecastDay):
            if model.objects.filter(woreda__in=woredas).exclude(source=SAMPLE).exists():
                raise CommandError(
                    "Real weather is already loaded for these woredas. "
                    "Made-up weather is only for an empty database."
                )
        load_sample_weather(woredas, today())
        save_forecast(get_source("sample"), woredas, today())
        self.stdout.write(
            self.style.SUCCESS(
                f"Made-up weather loaded for {len(woredas)} woredas, up to {today()}"
            )
        )
