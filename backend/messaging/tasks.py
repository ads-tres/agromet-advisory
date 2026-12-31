"""Sending in the background, so that nobody waits for hundreds of messages."""

import logging
import time
from contextlib import contextmanager

from celery import shared_task
from django.conf import settings
from django.db import connection
from django.db.models import Case, Value, When

from advisories.models import Batch

from .delivery import deliver, queue
from .demo import simulate
from .gateways import TryLater, get_gateway
from .models import OutboundMessage

logger = logging.getLogger("agromet.sms")


@shared_task(name="messaging.send_batch")
def send_batch(batch_id: int) -> int:
    """Put a sent batch in the queue and start sending."""
    batch = Batch.objects.filter(pk=batch_id, status=Batch.Status.SENT).first()
    if batch is None:  # taken back by "setup_demo --start-over"
        return 0
    queue(batch)
    done = send_waiting()
    if settings.DEMO_MODE and not get_gateway().is_real:
        simulate_answers.apply_async([batch_id], countdown=20)
    return done


@shared_task(name="messaging.send_waiting")
def send_waiting() -> int:
    """Send everything that waits, one after another. Also runs every 10 minutes.

    Only one worker does this at a time, so the speed limit holds. If another
    one is busy, it finds the new messages by itself. When the SMS company
    can't be reached, the rest waits for the next run.
    """
    done, gateway = 0, get_gateway()
    pause = 1 / settings.SMS_PER_SECOND if gateway.is_real else 0
    while _next() is not None:
        with only_one("sms") as mine:
            if not mine:
                return done
            while (number := _next()) is not None:
                started = time.monotonic()
                try:
                    status = deliver(number, gateway)
                except TryLater as problem:
                    logger.warning("Sending stopped for now: %s", problem)
                    return done
                done += 1
                # Nothing left the building for a skipped one, so nobody has to wait for it.
                if status != OutboundMessage.Status.SKIPPED:
                    time.sleep(max(0, pause - (time.monotonic() - started)))
    return done


def _next() -> int | None:
    """The next waiting message: warnings and alerts before weekly messages."""
    waiting = OutboundMessage.objects.filter(
        status=OutboundMessage.Status.QUEUED, message__batch__status=Batch.Status.SENT
    )
    urgency = Case(When(message__batch__kind=Batch.Kind.WEEKLY, then=Value(1)), default=Value(0))
    return waiting.order_by(urgency, "pk").values_list("pk", flat=True).first()


@contextmanager
def only_one(name: str):
    """True for one worker at a time. The database lets go of it if that worker crashes."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_try_advisory_lock(hashtext(%s))", [name])
        mine = cursor.fetchone()[0]
    try:
        yield mine
    finally:
        if mine:
            with connection.cursor() as cursor:
                cursor.execute("SELECT pg_advisory_unlock(hashtext(%s))", [name])


@shared_task(name="messaging.simulate_answers")
def simulate_answers(batch_id: int) -> int:
    """In a demo, made-up farmers seem to answer a few seconds later."""
    batch = Batch.objects.filter(pk=batch_id).first()
    return simulate(batch) if batch else 0
