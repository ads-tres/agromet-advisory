"""Send an approved batch to the farmers of its woredas."""

import logging
from collections import Counter
from dataclasses import dataclass

from django.conf import settings
from django.db import transaction
from django.db.models import Count
from django.utils import timezone

from audit.models import record
from farmers.models import Farmer

from .languages import LANGUAGES
from .models import Batch, Message, in_short
from .sms import measure
from .workflow import NotAllowed

logger = logging.getLogger("agromet.sending")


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
    """What pressing Send would do."""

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
    def language_totals(self) -> list[int]:
        return [sum(row.farmers[language] for row in self.rows) for language in LANGUAGES]


def farmers_by_language(woreda) -> Counter:
    """How many farmers would get a message: those who agreed and haven't stopped."""
    farmers = Farmer.objects.reachable().in_woredas([woreda])
    return Counter(dict(farmers.values_list("language").annotate(count=Count("pk")).order_by()))


def plan(batch: Batch) -> Plan:
    rows, blockers = [], []
    approved = batch.messages.filter(status=Message.Status.APPROVED)
    for message in approved.select_related("woreda").prefetch_related("bodies"):
        farmers = farmers_by_language(message.woreda)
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
    if chosen.blockers and not settings.DEMO_MODE:
        raise NotAllowed(f"These can't go to farmers yet, because {chosen.problem}.")

    for row in chosen.rows:
        for body in row.message.bodies.all():
            count = row.farmers[body.language]
            logger.info(
                "%s, %s, %s farmers: %s",
                row.message.woreda,
                LANGUAGES[body.language],
                count,
                body.text,
            )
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
    return chosen
