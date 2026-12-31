from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError

from climate.skill import check_forecasts
from config.clock import today
from geo.models import Woreda


class Command(BaseCommand):
    help = "Compare past forecasts with the rain that was measured, for each woreda."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=90, help="How many days back. Default 90")
        parser.add_argument(
            "--lead", type=int, default=1, help="Days between forecast and rain. Default 1"
        )

    def handle(self, *args, **options):
        end = today() - timedelta(days=1)
        results = check_forecasts(
            Woreda.objects.for_farmers(),
            end - timedelta(days=options["days"] - 1),
            end,
            options["lead"],
        )
        if not any(result.days for result in results):
            raise CommandError("There are no past forecasts to compare yet.")
        self.stdout.write(
            f"{'Woreda':<28}{'Days':>5}{'Right':>8}{'Rainy days':>12}{'Forecast':>10}"
            f"{'False alarms':>14}"
        )
        for r in results:
            right = "-" if r.accuracy is None else f"{r.accuracy}%"
            caught = "-" if r.hit_rate is None else f"{r.hit_rate}%"
            self.stdout.write(
                f"{r.woreda.name_en:<28}{r.days:>5}{right:>8}{r.rainy_days:>12}{caught:>10}"
                f"{r.false_alarms:>14}"
            )
        self.stdout.write(
            "\nRight: days when rain or no rain matched. Forecast: share of the rainy days "
            "that were forecast."
        )
