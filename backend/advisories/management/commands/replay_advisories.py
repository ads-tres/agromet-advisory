from datetime import timedelta
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from advisories.engine import Product
from advisories.replay import FORECAST_DAYS, replay
from climate.models import RainfallDay
from config.clock import today
from geo.models import Woreda

LABELS = {
    Product.HEAVY_RAIN: "Heavy rain",
    Product.RAIN_ONSET: "Start of rains",
    Product.DRY_SPELL: "Dry spell",
    Product.HARVEST_WINDOW: "Harvest",
    Product.WEEKLY_OUTLOOK: "Outlook",
}


class Command(BaseCommand):
    help = "Count the messages farmers would have received over the last three seasons."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=365)
        parser.add_argument("--output", type=Path, help="Write a page here instead of printing it")

    def handle(self, *args, **options):
        end = today() - timedelta(days=FORECAST_DAYS + 1)
        start = end - timedelta(days=options["days"] - 1)
        woredas = list(Woreda.objects.for_farmers().select_related("zone"))
        rain = RainfallDay.objects.filter(woreda__in=woredas, date__range=(start, end))
        if not rain.exists():
            raise CommandError("There is no measured rain for that time. Load rainfall first.")
        sources = ", ".join(sorted(set(rain.values_list("source", flat=True))))
        page = self._page([replay(w, start, end) for w in woredas], start, end, sources)
        if options["output"]:
            options["output"].write_text(page, encoding="utf-8")
            self.stdout.write(self.style.SUCCESS(f"Wrote {options['output']}"))
        else:
            self.stdout.write(page)

    @staticmethod
    def _page(results, start, end, sources) -> str:
        lines = [
            "# Replay: how many messages a farmer would have received",
            "",
            f"From {start:%d %B %Y} to {end:%d %B %Y}, which covers the last three seasons. "
            "The rules ran on every day as if the forecast had been exactly right. A weekly "
            "message goes out on Mondays, and an urgent alert on the day it's needed.",
            "",
            f"Rain data: {sources}."
            + (
                " **This is made-up weather, so the numbers only show that the rules and limits "
                "work.** Run `python manage.py replay_advisories --output ../docs/replay.md` "
                "again after loading real rainfall."
                if sources == "Sample"
                else ""
            ),
            "",
            "| Woreda | " + " | ".join(LABELS.values()) + " | Total | Most in one week |",
            "|---|" + "---:|" * (len(LABELS) + 2),
        ]
        for result in results:
            counts = " | ".join(str(result.counts[product]) for product in LABELS)
            lines.append(f"| {result.woreda} | {counts} | {result.total} | {result.busiest_week} |")
        average = sum(result.total for result in results) / len(results)
        lines += ["", f"On average a farmer would have received {average:.0f} messages in a year."]
        return "\n".join(lines) + "\n"
