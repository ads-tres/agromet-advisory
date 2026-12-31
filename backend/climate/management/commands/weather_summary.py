from django.core.management.base import BaseCommand, CommandError

from climate.forecasts import source_named
from climate.summary import summarise
from config.clock import today
from geo.models import Woreda


class Command(BaseCommand):
    help = "Recent rain, how it compares with normal, and the next 7 days, for each woreda."

    def handle(self, *args, **options):
        day = today()
        summaries = [summarise(woreda, day) for woreda in Woreda.objects.for_farmers()]
        if not summaries:
            raise CommandError("No woredas are covered yet. Run set_demo_zone first.")
        self.stdout.write(f"Weather on {day:%d %B %Y}\n\n")
        self.stdout.write(
            f"{'Woreda':<28}{'Last 30 days':>13}{'Normal':>9}  {'Compared':<24}Next 7 days"
        )
        for s in summaries:
            normal = "-" if s.normal_mm is None else f"{s.normal_mm:.0f} mm"
            compared = s.rain_class if s.percent is None else f"{s.percent}%, {s.rain_class}"
            ahead = (
                f"{s.next_week_mm:.0f} mm on {s.next_week_rainy_days} rainy days"
                if s.next_week
                else "no forecast"
            )
            self.stdout.write(
                f"{s.woreda.name_en:<28}{s.past_mm:>10.0f} mm{normal:>9}  {compared:<24}{ahead}"
            )
        for name in sorted({day.source for s in summaries for day in s.forecast[:1]}):
            source = source_named(name)
            self.stdout.write(f"\nForecast: {source.credit if source else name}")
