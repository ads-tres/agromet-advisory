from datetime import datetime, time, timedelta
from random import Random

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from advisories.languages import AMHARIC, OROMO
from config.clock import today
from farmers.models import Consent, Farmer, Household
from farmers.services import consent_text
from geo.models import Kebele, Woreda

COUNT = 300


class Command(BaseCommand):
    help = (
        "Add 300 made-up farmers. Their numbers don't exist (no Ethiopian mobile number "
        "starts with 0 after +251), so nobody can ever get a message by mistake."
    )

    @transaction.atomic
    def handle(self, *args, **options):
        woredas = list(Woreda.objects.for_farmers())
        if not woredas:
            raise CommandError("No woredas are covered yet. Run set_demo_zone first.")
        if Farmer.objects.filter(is_demo=True).exists():
            self.stdout.write("The made-up farmers are already there.")
            return
        call_command("load_consent_texts", stdout=self.stdout)
        texts = {language: consent_text(language) for language in (AMHARIC, OROMO)}
        dice = Random("demo farmers")  # noqa: S311
        # Registered over the last 11 weeks, most of them early on.
        first_day = timezone.make_aware(datetime.combine(today(), time(9))) - timedelta(days=77)
        made, household = 0, None
        for number in range(1, COUNT + 1):
            # Two in five households have a second phone, usually a woman's.
            second = household is not None and dice.random() < 0.4
            if not second:
                woreda = woredas[made % len(woredas)]
                kebele, _ = Kebele.objects.get_or_create(
                    woreda=woreda, name_en=f"Kebele {dice.randint(1, 5):02}"
                )
                household = Household.objects.create(kebele=kebele)
                language = OROMO if dice.random() < 0.8 else AMHARIC
                made += 1
            woman = dice.random() < (0.85 if second else 0.25)
            farmer = Farmer(
                household=household,
                language=language,
                gender=Farmer.Gender.WOMAN if woman else Farmer.Gender.MAN,
                is_youth=dice.random() < 0.35,
                is_demo=True,
            )
            farmer.phone = f"+251{number:09}"
            farmer.save()
            Consent.objects.create(
                farmer=farmer,
                text=texts[language],
                given_at=first_day + timedelta(days=dice.triangular(0, 75, 10)),
                how=Consent.How.DEMO,
            )
            if second:
                household = None
        self.stdout.write(self.style.SUCCESS(f"{COUNT} made-up farmers in {len(woredas)} woredas"))
