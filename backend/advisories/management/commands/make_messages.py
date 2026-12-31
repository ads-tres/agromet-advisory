from django.core.management.base import BaseCommand, CommandError

from advisories.messages import MissingText
from advisories.tasks import make_alerts, make_weekly_messages
from climate.models import ForecastDay
from config.clock import today
from geo.models import Woreda


class Command(BaseCommand):
    help = "Write this week's messages and any urgent alerts now, without waiting for Monday."

    def handle(self, *args, **options):
        woredas = Woreda.objects.for_farmers()
        if not woredas:
            raise CommandError("No woredas are covered yet. Run set_demo_zone first.")
        if not any(ForecastDay.objects.latest_for(woreda, today()) for woreda in woredas):
            raise CommandError("There is no up-to-date forecast. Run fetch_forecast first.")
        try:
            weekly, urgent = make_weekly_messages(), make_alerts()
        except MissingText as error:
            raise CommandError(str(error)) from error
        self.stdout.write(
            self.style.SUCCESS(f"{weekly} weekly messages and {urgent} urgent alerts to check")
        )
