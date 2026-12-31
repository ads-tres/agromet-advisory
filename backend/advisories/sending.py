"""Send an approved batch to the farmers of its woredas."""

from collections import Counter
from dataclasses import dataclass
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.db.models import Count
from django.utils import timezone

from audit.models import record
from farmers.models import Farmer
from messaging.gateways import get_gateway
from messaging.models import OutboundMessage
from messaging.tasks import send_batch
from telegram_bot.tasks import tell_agents

from .languages import LANGUAGES
from .models import Batch, Message, in_short
from .sms import measure
from .workflow import NotAllowed


@dataclass
class Row:
    message: Message
    farmers: Counter  # by language
    sms: int

    @property
    def counts(self) -> list[int]:
        """Farmers in the order of LANGUAGES, for a table."""
        return [self.farmers[language] for language in LANGUAGES]


@dataclass
class Plan:
    """What pressing Send would do, or did."""

    batch: Batch
    rows: list[Row]
    blockers: list[str]

    @property
    def problem(self) -> str:
        return in_short(self.blockers)

    @property
    def farmers(self) -> int:
        return sum(row.farmers.total() for row in self.rows)

    @property
    def sms(self) -> int:
        return sum(row.sms for row in self.rows)

    @property
    def cost(self) -> Decimal | None:
        """In birr, or None until the price is known."""
        price = settings.SMS_PRICE_BIRR
        return self.sms * price if price is not None else None

    @property
    def language_totals(self) -> list[int]:
        return [sum(row.farmers[language] for row in self.rows) for language in LANGUAGES]


def farmers_by_language(message: Message) -> Counter:
    """How many farmers it went to. Before that, those who agreed and haven't stopped."""
    farmers = message.outbound.all()
    if not (message.batch.is_sent and farmers.exists()):
        farmers = Farmer.objects.reachable().in_woredas([message.woreda])
    return Counter(dict(farmers.values_list("language").annotate(count=Count("pk")).order_by()))


def plan(batch: Batch) -> Plan:
    rows, blockers = [], []
    approved = batch.messages.filter(status=Message.Status.APPROVED)
    for message in approved.select_related("woreda").prefetch_related("bodies"):
        farmers = farmers_by_language(message)
        parts = {body.language: measure(body.text).parts for body in message.bodies.all()}
        rows.append(Row(message, farmers, sum(n * parts[lang] for lang, n in farmers.items())))
        blockers += [problem for problem in message.blockers() if problem not in blockers]
    return Plan(batch, rows, blockers)


@transaction.atomic
def send(batch: Batch, user) -> Plan:
    batch = Batch.objects.select_for_update().get(pk=batch.pk)
    if batch.is_sent:
        raise NotAllowed("These messages were already sent.")
    if batch.status != Batch.Status.APPROVED:
        raise NotAllowed("Every message must be approved or rejected before sending.")
    chosen = plan(batch)
    # Demo mode allows unchecked words only as long as no phone really rings.
    if chosen.blockers and (get_gateway().is_real or not settings.DEMO_MODE):
        raise NotAllowed(f"These can't go to farmers yet, because {chosen.problem}.")
    batch.status, batch.sent_at, batch.sent_by = Batch.Status.SENT, timezone.now(), user
    batch.save()
    record(
        user,
        "batch.sent",
        f"Sent {len(chosen.rows)} messages ({batch.get_kind_display().lower()}) "
        f"to {chosen.farmers} farmers",
        batch=batch.pk,
        sms=chosen.sms,
    )
    transaction.on_commit(lambda: send_batch.delay(batch.pk))
    transaction.on_commit(lambda: tell_agents.delay(batch.pk))
    return chosen


def progress(batch: Batch) -> list[tuple[str, int]]:
    """How far the SMS of a sent batch have come, for example [("Delivered", 280)]."""
    counts = Counter(
        OutboundMessage.objects.filter(message__batch=batch).values_list("status", flat=True)
    )
    return [(label, counts[code]) for code, label in OutboundMessage.Status.choices if counts[code]]
