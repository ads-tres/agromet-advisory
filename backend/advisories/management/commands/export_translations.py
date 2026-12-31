from calendar import day_name
from datetime import date
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from advisories.engine import Advisory, Confidence, Product
from advisories.languages import LANGUAGES, MONTHS, WEEKDAYS
from advisories.messages import SMS, VOICE, render
from advisories.models import Crop, MessageText, Season
from farmers.models import ConsentText
from geo.models import Woreda
from telegram_bot.texts import all_texts

INTRO = """# Messages to check

Drafts in Amharic and Afaan Oromo, for a fluent speaker to check. No message goes to a real farmer until its words are checked and its advice is approved.

**How to check**

1. Read the whole messages first. Would a farmer in the zone understand them the first time?
2. Then go through the pieces. If one is right, write "OK" in the last column. If not, write the better wording there.
3. Keep the words in curly brackets, such as `{days}`, exactly as they are. The program fills them in.
4. Keep it short. A whole Afaan Oromo message must fit in one SMS, and an Amharic one in two.
5. Add your name and the date at the bottom.

The corrections then go into the admin, under Advisories, Message texts. This page is made by `python manage.py export_translations --output ../docs/translations.md`.
"""  # noqa: E501

AGREEMENT = (
    "We'll send you weather and farming messages by SMS and phone call. We keep only your phone "
    "number, name, language and kebele, and whether you're a woman or young if you want to say. "
    "We give them to nobody else. The messages are free. You can answer 1 if a message helped "
    "you, or 2 if it didn't. You can stop at any time, and have your details deleted, by sending "
    "the word to stop or by telling your development agent. Do you agree?"
)

MONDAY, FRIDAY = date(2026, 6, 22), date(2026, 6, 26)
RAINY = {"season": "Kiremt", "rainy_dates": ["2026-06-23", "2026-06-24", "2026-06-26"]}
EXAMPLES = [
    (Product.HEAVY_RAIN, "heavy_rain", Confidence.VERY_LIKELY),
    (Product.RAIN_ONSET, "rain_onset", Confidence.LIKELY),
    (Product.RAIN_ONSET, "rain_onset_wait", Confidence.POSSIBLE),
    (Product.DRY_SPELL, "dry_spell", Confidence.LIKELY),
    (Product.HARVEST_WINDOW, "harvest_window", Confidence.LIKELY),
    (Product.WEEKLY_OUTLOOK, "outlook_dry", Confidence.VERY_LIKELY),
    (Product.WEEKLY_OUTLOOK, "outlook_mixed", Confidence.LIKELY),
    (Product.WEEKLY_OUTLOOK, "outlook_wet", Confidence.LIKELY),
]


class Command(BaseCommand):
    help = "Write a page for the people who check the Amharic and Afaan Oromo texts."

    def add_arguments(self, parser):
        parser.add_argument("--output", type=Path, help="Write a page here instead of printing it")

    def handle(self, *args, **options):
        if not MessageText.objects.exists():
            raise CommandError("There are no texts yet. Run load_message_texts first.")
        page = "\n".join([INTRO, *(self._language(code) for code in LANGUAGES)])
        if options["output"]:
            options["output"].write_text(page, encoding="utf-8")
            self.stdout.write(self.style.SUCCESS(f"Wrote {options['output']}"))
        else:
            self.stdout.write(page)

    def _language(self, language: str) -> str:
        parts = [f"## {LANGUAGES[language]}\n", "### Whole messages\n", self._examples(language)]
        for kind, title in MessageText.Kind.choices:
            texts = MessageText.objects.filter(language=language, kind=kind)
            rows = [(t.meaning, t.text, t.get_status_display(), "") for t in texts]
            heading = ("English meaning", "Draft", "Status", "OK, or better wording")
            parts += [f"### {title}s\n", _table(heading, rows)]

        places = [*Woreda.objects.active(), *Season.objects.filter(zone=None), *Crop.objects.all()]
        names = [(place.name_en, place.name_in(language), "") for place in places]
        names += [(day, word, "") for day, word in zip(day_name, WEEKDAYS[language], strict=True)]
        names += [(f"Month {n}", word, "") for n, word in enumerate(MONTHS[language], 1)]
        parts += ["### Names\n", _table(("English", "Draft", "OK, or better wording"), names)]
        parts += ["### Agreement, read to a farmer at registration\n", _agreement(language)]
        rows = [(row["en"], row[language], "") for row in all_texts().values()]
        parts += ["### Telegram bot for development agents\n"]
        parts += [_table(("English meaning", "Draft", "OK, or better wording"), rows)]
        parts.append("Checked by (name and date): ______________________\n")
        return "\n".join(parts)

    @staticmethod
    def _examples(language: str) -> str:
        woreda = Woreda.objects.for_farmers().first()
        if woreda is None:
            raise CommandError("No woredas are covered yet. Run set_demo_zone first.")
        advisories = [
            Advisory(product, MONDAY, FRIDAY, sure, action, RAINY)
            for product, action, sure in EXAMPLES
        ]
        lines = [
            f"{number}. {render(advisory, woreda, language, SMS, MONDAY, True).text}"
            for number, advisory in enumerate(advisories, 1)
        ]
        spoken = render(advisories[0], woreda, language, VOICE, MONDAY, True).text
        return "\n".join(lines) + f"\n\nThe first one as a voice call:\n\n> {spoken}\n"


def _agreement(language: str) -> str:
    text = ConsentText.objects.filter(language=language).first()
    if text is None:
        raise CommandError("There is no consent text yet. Run load_consent_texts first.")
    return f"In English: {AGREEMENT}\n\n> {text.text}\n"


def _table(heading: tuple[str, ...], rows: list[tuple[str, ...]]) -> str:
    lines = [heading, ("---",) * len(heading), *rows]
    return "\n".join("| " + " | ".join(line) + " |" for line in lines) + "\n"
