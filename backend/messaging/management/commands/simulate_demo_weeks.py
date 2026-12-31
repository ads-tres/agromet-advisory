from datetime import datetime, time, timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from advisories.batches import covered_zones, make_weekly
from advisories.models import Batch, Message
from config.clock import today
from dashboard.reach import monday_of
from messaging.delivery import queue
from messaging.demo import simulate
from messaging.models import OutboundMessage


class Command(BaseCommand):
    help = (
        "Make up the past weeks of a demo: messages, deliveries and answers from the made-up "
        "farmers. Only in demo mode. Nothing is sent."
    )

    def add_arguments(self, parser):
        parser.add_argument("--weeks", type=int, default=7)

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEMO_MODE:
            raise CommandError("Set DEMO_MODE=True first. This only makes sense in a demo.")
        this_week, made = monday_of(today()), 0
        for back in range(options["weeks"], 0, -1):
            day = this_week - timedelta(weeks=back)
            for zone in covered_zones():
                if Batch.objects.filter(zone=zone, kind=Batch.Kind.WEEKLY, day=day).exists():
                    continue
                batch = make_weekly(zone, day)
                if batch is None:
                    continue
                moment = timezone.make_aware(datetime.combine(day, time(8, 30)))
                batch.messages.update(status=Message.Status.APPROVED, decided_at=moment)
                batch.status, batch.sent_at = Batch.Status.SENT, moment
                batch.save()
                queue(batch)
                self._forget_later_farmers(batch, moment)
                OutboundMessage.objects.filter(message__batch=batch).update(
                    status=OutboundMessage.Status.SENT, gateway="made up", sent_at=moment
                )
                simulate(batch, moment)
                made += 1
        self.stdout.write(self.style.SUCCESS(f"{made} past weeks made up"))

    @staticmethod
    def _forget_later_farmers(batch: Batch, moment: datetime) -> None:
        """Farmers who only registered after that week didn't get its message."""
        OutboundMessage.objects.filter(
            message__batch=batch, farmer__consents__given_at__gt=moment
        ).delete()
