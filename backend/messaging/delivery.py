"""Queue, send and follow up the messages of a batch."""

from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from advisories.models import Batch, Message
from farmers.models import Farmer
from farmers.phones import mask

from .gateways import Gateway, NotAllowed, Refused, TryLater, Unsure
from .models import OutboundMessage

Status = OutboundMessage.Status

# Old weather advice can do harm, so a message that got stuck isn't sent the next day.
USEFUL_FOR = timedelta(hours=24)

# Words that SMS companies use in delivery reports, in capitals and without spaces.
DELIVERED = {"DELIVERED", "DELIVRD"}
FAILED = {"FAILED", "UNDELIVERED", "UNDELIV", "REJECTED", "REJECTD", "EXPIRED", "ERROR"}


@transaction.atomic
def queue(batch: Batch) -> int:
    """One waiting SMS for each farmer who agreed. Running it again adds nobody twice."""
    added = 0
    approved = batch.messages.filter(status=Message.Status.APPROVED).select_related("woreda")
    for message in approved:
        farmers = Farmer.objects.reachable().in_woredas([message.woreda]).order_by("pk")
        rows = [
            OutboundMessage(
                message=message,
                farmer=farmer,
                language=farmer.language,
                gender=farmer.gender,
                is_youth=farmer.is_youth,
            )
            for farmer in farmers
        ]
        before = message.outbound.count()
        OutboundMessage.objects.bulk_create(rows, ignore_conflicts=True, batch_size=1000)
        added += message.outbound.count() - before
    return added


def deliver(pk: int, gateway: Gateway) -> str:
    """Send one waiting SMS and return its new status.

    The row is claimed first. Whoever comes second finds nothing to do, so two
    workers can never send the same message. Raises TryLater after putting the
    message back in the queue.
    """
    claimed = OutboundMessage.objects.filter(pk=pk, status=Status.QUEUED)
    if not claimed.update(status=Status.SENDING, gateway=gateway.name):
        return OutboundMessage.objects.values_list("status", flat=True).get(pk=pk)

    sms = OutboundMessage.objects.select_related("message", "farmer").get(pk=pk)
    try:
        sms.gateway_id = gateway.send(*_check(sms, gateway), str(sms.reference))
    except TryLater:
        OutboundMessage.objects.filter(pk=pk).update(status=Status.QUEUED)
        raise
    except NotAllowed as problem:
        sms.status, sms.note = Status.SKIPPED, str(problem)
    except Refused as problem:
        sms.status, sms.note = Status.FAILED, str(problem)[:300]
    except Unsure as problem:
        sms.status, sms.note = Status.UNSURE, str(problem)[:300]
    else:
        sms.status, sms.sent_at = Status.SENT, timezone.now()
    sms.save(update_fields=["status", "note", "gateway_id", "sent_at"])
    return sms.status


def _check(sms: OutboundMessage, gateway: Gateway) -> tuple[str, str]:
    """(number, text), or a reason why this farmer gets nothing."""
    farmer = sms.farmer
    if farmer is None or farmer.consent is None:
        raise NotAllowed("The farmer stopped the messages.")
    if sms.created_at < timezone.now() - USEFUL_FOR:
        raise NotAllowed("Too late to be useful.")
    if gateway.is_real and farmer.is_demo:
        raise NotAllowed("A made-up farmer.")
    if gateway.is_real and sms.message.blockers():
        raise NotAllowed("The words or the advice haven't been checked yet.")
    return farmer.phone, sms.message.bodies.get(language=sms.language).text


def cancel_waiting(farmer: Farmer) -> int:
    """Nothing more goes out to a farmer who stops."""
    waiting = farmer.outbound.filter(status=Status.QUEUED)
    return waiting.update(status=Status.SKIPPED, note="The farmer stopped the messages.")


def report(reference: str, word: str) -> bool:
    """A delivery report from the SMS company. False when it's about nothing we sent."""
    word = "".join(word.split()).upper()
    known = OutboundMessage.objects.filter(reference=reference)
    if word in DELIVERED:
        changed = known.exclude(status=Status.DELIVERED)
        changed.update(status=Status.DELIVERED, delivered_at=timezone.now(), note="")
    elif word in FAILED:
        # A late "failed" doesn't undo a delivery.
        failed = known.exclude(status=Status.DELIVERED)
        failed.update(status=Status.FAILED, note=mask(f"SMS company: {word}")[:300])
    return known.exists()
