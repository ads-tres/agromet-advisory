"""Make the week's messages, and urgent alerts, ready for officers to check."""

from collections.abc import Iterable
from datetime import date, timedelta

from django.db import transaction

from audit.models import record
from config.clock import monday_of
from geo.models import Woreda, Zone

from .engine import Finding, Product, evaluate
from .engine.limits import Sent, choose
from .inputs import thresholds, weather_for
from .languages import LANGUAGES
from .messages import SMS, Texts, is_official, render
from .models import Batch, Message, MessageBody


def covered_zones() -> Iterable[Zone]:
    return Zone.objects.filter(woredas__is_active=True, woredas__is_town=False).distinct()


def already_told(woreda: Woreda, today: date) -> list[Sent]:
    """Messages of the last week that weren't rejected, so they aren't repeated."""
    recent = Message.objects.filter(
        woreda=woreda, batch__day__gte=today - timedelta(days=7), batch__day__lte=today
    ).exclude(status=Message.Status.REJECTED)
    return [
        Sent(Product(m.product), m.batch.day, m.start, m.end, m.batch.kind == Batch.Kind.URGENT)
        for m in recent.exclude(product=Message.OFFICIAL).select_related("batch")
    ]


def make_weekly(zone: Zone, today: date) -> Batch | None:
    return _make(zone, today, Batch.Kind.WEEKLY)


def make_alert(zone: Zone, today: date) -> Batch | None:
    return _make(zone, today, Batch.Kind.URGENT)


@transaction.atomic
def _make(zone: Zone, today: date, kind: str) -> Batch | None:
    """Add a message for each woreda that needs one and doesn't have it yet.

    Safe to run again: messages that are already there are left alone, so a
    late forecast only fills the gaps. Returns None when there's nothing to say.
    A week has one set of weekly messages, whichever day they were made.
    """
    since = monday_of(today) if kind == Batch.Kind.WEEKLY else today
    known = Batch.objects.select_for_update().filter(zone=zone, kind=kind)
    batch = known.filter(day__range=(since, today)).first()
    if batch and batch.is_sent:
        return batch
    limits, texts, added = thresholds(), Texts(), []
    done = set(batch.messages.values_list("woreda_id", flat=True)) if batch else set()
    for woreda in Woreda.objects.for_farmers().filter(zone=zone).exclude(pk__in=done):
        findings = [f for f in evaluate(weather_for(woreda, today), limits) if f.advisory]
        for advisory in choose(
            [finding.advisory for finding in findings],
            today,
            is_weekly_day=kind == Batch.Kind.WEEKLY,
            sent=already_told(woreda, today),
        ):
            if advisory.is_urgent != (kind == Batch.Kind.URGENT):
                continue
            finding = next(f for f in findings if f.advisory is advisory)
            batch = batch or Batch.objects.create(zone=zone, kind=kind, day=today)
            added.append(_save(batch, woreda, finding, texts, today))
    if added:
        names = ", ".join(message.woreda.name_en for message in added)
        record(
            None,
            "batch.made",
            f"Wrote {len(added)} messages ({batch.get_kind_display().lower()}): {names}",
            batch=batch.pk,
        )
    return batch


def _save(batch: Batch, woreda: Woreda, finding: Finding, texts: Texts, today: date) -> Message:
    advisory = finding.advisory
    official = is_official(woreda, today)
    message = Message.objects.create(
        batch=batch,
        woreda=woreda,
        product=advisory.product,
        start=advisory.start,
        end=advisory.end,
        confidence=advisory.confidence,
        action=advisory.action,
        evidence=advisory.evidence,
        reason=finding.reason,
        is_official=official,
    )
    for language in LANGUAGES:
        words = render(advisory, woreda, language, SMS, today, official, texts)
        MessageBody.objects.create(
            message=message,
            language=language,
            text=words.text,
            original=words.text,
            pieces=words.pieces,
        )
    return message
