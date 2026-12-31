"""Sending in the background, so that nobody waits for hundreds of messages."""

from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.utils import timezone

from advisories.models import Batch

from .delivery import deliver, queue
from .demo import simulate
from .gateways import TryLater, get_gateway
from .models import OutboundMessage


@shared_task(name="messaging.send_batch")
def send_batch(batch_id: int) -> int:
    """Queue a sent batch and start each message by itself, so one failure stops no other."""
    batch = Batch.objects.get(pk=batch_id, status=Batch.Status.SENT)
    queue(batch)
    waiting = OutboundMessage.objects.filter(
        message__batch=batch, status=OutboundMessage.Status.QUEUED
    )
    numbers = list(waiting.values_list("pk", flat=True))
    for number in numbers:
        send_one.delay(number)
    if settings.DEMO_MODE and not get_gateway().is_real:
        simulate_answers.apply_async([batch_id], countdown=20)
    return len(numbers)


@shared_task(name="messaging.simulate_answers")
def simulate_answers(batch_id: int) -> int:
    """In a demo, made-up farmers seem to answer a few seconds later."""
    return simulate(Batch.objects.get(pk=batch_id))


@shared_task(name="messaging.send_waiting")
def send_waiting() -> int:
    """Pick up messages that got stuck, for example when a server restarted.

    Starting one twice does no harm: only the first to claim it sends it.
    """
    stuck = OutboundMessage.objects.filter(
        status=OutboundMessage.Status.QUEUED,
        message__batch__status=Batch.Status.SENT,
        created_at__lt=timezone.now() - timedelta(minutes=10),
    )
    numbers = list(stuck.values_list("pk", flat=True)[:5000])
    for number in numbers:
        send_one.delay(number)
    return len(numbers)


@shared_task(
    name="messaging.send_one",
    bind=True,
    rate_limit=settings.SMS_RATE_LIMIT,
    autoretry_for=(TryLater,),
    retry_backoff=60,
    retry_backoff_max=1800,
    max_retries=6,
)
def send_one(self, number: int) -> str:
    return deliver(number, get_gateway())
