import secrets
from datetime import datetime, time, timedelta
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

import telegram_bot
from advisories.models import Batch, Crop
from climate.models import SAMPLE, RainfallDay
from config.clock import today
from dashboard.models import Officer
from dashboard.reach import monday_of
from farmers.models import Farmer
from geo.models import Woreda, Zone
from messaging.models import InboundMessage, OutboundMessage
from telegram_bot.models import Agent, FieldReport

PHOTO = Path(telegram_bot.__file__).parent / "data" / "demo_photo.jpg"

# Made-up people. "(demo)" is part of the name, so that nobody takes them for real ones.
OFFICERS = [
    ("zone", "Almaz (demo)", Officer.Role.ZONE, None),
    ("boset", "Tolasa (demo)", Officer.Role.WOREDA, "Boset"),
    ("admin", "Hana (demo)", Officer.Role.ADMIN, None),
]
AGENTS = [("Dawit (demo)", "Boset"), ("Chaltu (demo)", "Adama"), ("Girma (demo)", "Gimbichu")]
# days ago, agent, what they reported
REPORTS = [
    (6, 0, {"kind": "planting", "crop": "Maize", "planted_percent": 75, "place": "Dire"}),
    (4, 2, {"kind": "rain", "rain": "good"}),
    (3, 1, {"kind": "rain", "rain": "none", "note": "Nothing for three days."}),
    (2, 2, {"kind": "planting", "crop": "Wheat", "planted_percent": 25}),
    (1, 0, {"kind": "pest", "crop": "Maize", "place": "Dire", "note": "Holes in the leaves"}),
]
REPLIES = [
    ("Boset", "Roobni ganda keenyatti hin dhufne."),  # The rain didn't come to our kebele.
    ("Gimbichu", "ዝናቡ መቼ ይቆማል?"),  # When does the rain stop?
]


class Command(BaseCommand):
    help = (
        "Set up the whole demo with one command: the zone, weather, farmers, officers and this "
        "week's messages. Needs no internet. Safe to run again."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--start-over",
            action="store_true",
            help="Take back this week's messages, to rehearse sending them again",
        )
        parser.add_argument(
            "--new-passwords", action="store_true", help="Give the demo officers new passwords"
        )

    def handle(self, *args, **options):
        if not settings.DEMO_MODE:
            raise CommandError("Set DEMO_MODE=True in .env first. This is only for a demo.")
        if options["start_over"]:
            self._start_over()

        def run(name: str, **details):
            call_command(name, stdout=self.stdout, stderr=self.stderr, **details)

        if not Woreda.objects.exists():
            run("load_boundaries", sample=True)
        call_command("set_demo_zone", stdout=self.stderr if options["verbosity"] > 1 else Quiet())
        covered = Woreda.objects.for_farmers()
        if RainfallDay.objects.filter(woreda__in=covered).exclude(source=SAMPLE).exists():
            self.stdout.write("Real weather is loaded, so it's kept.")
        else:
            run("load_sample_weather")
        for name in ("load_sample_calendar", "load_message_texts", "seed_demo_farmers"):
            run(name)
        run("simulate_demo_weeks")
        self._add_field_work()
        run("make_messages")
        passwords = self._add_officers(options["new_passwords"])

        self.stdout.write(self.style.SUCCESS(f"\nThe demo is ready. It's {today():%A %d %B %Y}."))
        self.stdout.write("Open http://localhost:8000/ and sign in as:")
        for name, _, role, _ in OFFICERS:
            word = passwords.get(name) or "the password you already have"
            self.stdout.write(f"  {name:<6} {word:<28} {Officer.Role(role).label.lower()}")
        if passwords:
            self.stdout.write("Write the passwords down: they aren't shown again.")
        self.stdout.write("Before the meeting, run rehearse_demo to check everything once.")

    @transaction.atomic
    def _start_over(self):
        """Undo a rehearsal. Only this week's batches go; the log keeps what happened."""
        batches = Batch.objects.filter(day__gte=monday_of(today()))
        OutboundMessage.objects.filter(message__batch__in=batches).delete()
        count = batches.count()
        batches.delete()
        self.stdout.write(f"Took back {count} batches of this week.")

    @transaction.atomic
    def _add_officers(self, new_passwords: bool) -> dict[str, str]:
        zone = Zone.objects.filter(woredas__is_active=True).first()
        passwords = {}
        for name, full_name, role, woreda in OFFICERS:
            user, created = get_user_model().objects.get_or_create(
                username=name, defaults={"first_name": full_name}
            )
            if role == Officer.Role.ADMIN:
                user.is_staff = user.is_superuser = True
            if created or new_passwords:
                passwords[name] = secrets.token_urlsafe(9)
                user.set_password(passwords[name])
            user.save()
            place = {}
            if role == Officer.Role.ZONE:
                place["zone"] = zone
            elif role == Officer.Role.WOREDA:
                rural = Woreda.objects.for_farmers()
                place["woreda"] = rural.filter(name_en=woreda).first() or rural.first()
            Officer.objects.update_or_create(
                user=user, defaults={"role": role, "woreda": None, "zone": None} | place
            )
        return passwords

    @transaction.atomic
    def _add_field_work(self):
        """Agents, field reports and replies, so that no page of the demo is empty."""
        if Agent.objects.filter(name__endswith="(demo)").exists():
            return
        rural = list(Woreda.objects.for_farmers())
        by_name = {woreda.name_en: woreda for woreda in rural}
        agents = [
            Agent.objects.create(name=name, woreda=by_name.get(place, rural[0]))
            for name, place in AGENTS
        ]
        morning = timezone.make_aware(datetime.combine(today(), time(8, 40)))
        for days_ago, number, details in REPORTS:
            details = dict(details)
            crop = Crop.objects.filter(name_en=details.pop("crop", None)).first()
            agent = agents[number]
            found = FieldReport(agent=agent, woreda=agent.woreda, crop=crop, **details)
            if found.kind == FieldReport.Kind.PEST:
                found.photo.save("photo.jpg", ContentFile(PHOTO.read_bytes()), save=False)
            found.save()
            moment = morning - timedelta(days=days_ago)
            FieldReport.objects.filter(pk=found.pk).update(created_at=moment)
        for place, text in REPLIES:
            woreda = by_name.get(place, rural[0])
            farmer = Farmer.objects.filter(is_demo=True).in_woredas([woreda]).first()
            reply = InboundMessage.objects.create(
                farmer=farmer, kind=InboundMessage.Kind.OTHER, text=text
            )
            moment = morning - timedelta(days=1)
            InboundMessage.objects.filter(pk=reply.pk).update(received_at=moment)
        self.stdout.write(f"{len(agents)} agents, {len(REPORTS)} field reports and some replies")


class Quiet:
    """Somewhere for a long list to go."""

    def write(self, text):
        pass
