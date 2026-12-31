from datetime import date

from django.core.management.base import BaseCommand, CommandError

from advisories.engine import evaluate
from advisories.engine.limits import choose
from advisories.inputs import thresholds, weather_for
from advisories.languages import LANGUAGES
from advisories.messages import SMS, MissingText, is_official, render
from advisories.models import ThresholdSet
from advisories.sms import describe
from config.clock import today
from geo.models import Woreda


class Command(BaseCommand):
    help = "Show which rules fired for a woreda, and why the others didn't."

    def add_arguments(self, parser):
        parser.add_argument("--woreda", required=True, help="Name or code")
        parser.add_argument("--date", type=date.fromisoformat, help="YYYY-MM-DD. Default: today")

    def handle(self, *args, **options):
        name, day = options["woreda"], options["date"] or today()
        covered = Woreda.objects.active().select_related("zone")
        woreda = covered.filter(code=name).first() or covered.filter(name_en__iexact=name).first()
        if woreda is None:
            names = ", ".join(covered.values_list("name_en", flat=True))
            raise CommandError(f"No covered woreda called {name}. Covered: {names or 'none'}")

        findings = evaluate(weather_for(woreda, day), thresholds())
        in_use = ThresholdSet.objects.get(in_use=True)
        self.stdout.write(f"{woreda}, {day:%A %d %B %Y}. Rule settings: {in_use}\n\n")
        for finding in findings:
            fired = finding.advisory is not None
            mark = self.style.SUCCESS("YES") if fired else "no "
            self.stdout.write(f"{mark}  {finding.product.value:<16}{finding.reason}")
            if fired:
                advisory = finding.advisory
                self.stdout.write(
                    f"{'':21}{advisory.start} to {advisory.end}, {advisory.confidence.value}, "
                    f"action: {advisory.action}"
                )
        advisories = [finding.advisory for finding in findings if finding.advisory]
        chosen = choose(advisories, day, is_weekly_day=True)
        self.stdout.write(
            "\nIf this were a weekly day, farmers would get: "
            + (", ".join(advisory.product.value for advisory in chosen) or "nothing")
        )
        official = is_official(woreda, day)
        for advisory in chosen:
            for language, name in LANGUAGES.items():
                try:
                    message = render(advisory, woreda, language, SMS, day, official)
                except MissingText as error:
                    self.stdout.write(self.style.WARNING(f"\n{error}"))
                    return
                size = describe(message.text, language)
                self.stdout.write(f"\n{name}, {size}:\n  {message.text}")
