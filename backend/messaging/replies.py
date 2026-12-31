"""What to do with an SMS from a farmer."""

from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from farmers import services
from farmers.models import Consent, Farmer
from farmers.phones import InvalidPhone, mask, normalise

from .delivery import cancel_waiting
from .models import InboundMessage, OutboundMessage

# An answer this long after a message isn't about that message any more.
ABOUT_FOR = timedelta(days=14)
ANSWERS = {"1": True, "፩": True, "2": False, "፪": False}


@transaction.atomic
def receive(phone: str, text: str) -> InboundMessage:
    """Save a reply and act on it. Someone we don't know is saved without a number."""
    Kind = InboundMessage.Kind
    try:
        farmer = Farmer.objects.with_phone(normalise(phone)).first()
    except InvalidPhone:
        farmer = None
    text = " ".join(text.split())[:1000]
    if services.is_stop_word(text):
        if farmer:
            services.stop(farmer, Consent.How.SMS)
            cancel_waiting(farmer)
        return InboundMessage.objects.create(farmer=farmer, kind=Kind.STOP, text=mask(text))

    about = _last_message(farmer) if farmer else None
    answer = ANSWERS.get(text.strip(" .!።"))
    if answer is None:
        kind = Kind.OTHER
    else:
        kind = Kind.USEFUL if answer else Kind.NOT_USEFUL
        if about:
            about.useful = answer
            about.save(update_fields=["useful"])
    return InboundMessage.objects.create(farmer=farmer, about=about, kind=kind, text=mask(text))


def _last_message(farmer: Farmer) -> OutboundMessage | None:
    received = farmer.outbound.filter(
        status__in=[OutboundMessage.Status.SENT, OutboundMessage.Status.DELIVERED],
        sent_at__gte=timezone.now() - ABOUT_FOR,
    )
    return received.order_by("-sent_at").first()
