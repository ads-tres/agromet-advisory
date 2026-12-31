"""Pretend answers from made-up farmers, so a demo can show what comes back."""

from datetime import datetime
from random import Random

from django.conf import settings
from django.utils import timezone

from advisories.models import Batch

from .models import OutboundMessage

FAILS, ANSWERS, FINDS_USEFUL = 0.07, 0.34, 0.82


def simulate(batch: Batch, moment: datetime | None = None) -> int:
    """Mark a sent batch as delivered and answered. Only in demo mode, only for made-up farmers."""
    if not settings.DEMO_MODE:
        return 0
    moment = moment or timezone.now()
    rows = list(
        OutboundMessage.objects.filter(
            message__batch=batch, farmer__is_demo=True, status=OutboundMessage.Status.SENT
        )
    )
    for sms in rows:
        dice = Random(f"{sms.farmer_id} {batch.day}")  # noqa: S311
        if dice.random() < FAILS:
            sms.status, sms.note = OutboundMessage.Status.FAILED, "Phone switched off (made up)"
            continue
        sms.status, sms.delivered_at = OutboundMessage.Status.DELIVERED, moment
        if dice.random() < ANSWERS:
            sms.useful = dice.random() < FINDS_USEFUL
    OutboundMessage.objects.bulk_update(
        rows, ["status", "note", "delivered_at", "useful"], batch_size=500
    )
    return len(rows)
