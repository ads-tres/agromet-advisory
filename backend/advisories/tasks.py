"""Scheduled message jobs. The times are in CELERY_BEAT_SCHEDULE in config/settings.py."""

from celery import shared_task

from climate.runs import recorded
from config.clock import today

from .batches import covered_zones, make_alert, make_weekly
from .models import Message


@shared_task(name="advisories.make_weekly_messages")
def make_weekly_messages() -> int:
    return _make("Weekly messages", make_weekly)


@shared_task(name="advisories.make_alerts")
def make_alerts() -> int:
    return _make("Urgent alerts", make_alert)


def _make(job: str, make) -> int:
    with recorded(job) as run:
        batches = [batch for zone in covered_zones() if (batch := make(zone, today()))]
        waiting = Message.objects.filter(batch__in=batches, status=Message.Status.WAITING)
        count = waiting.count()
        run.message = f"{count} messages ready to check"
    return count
