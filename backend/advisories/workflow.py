"""What officers do with messages. Every step is checked here and written to the log."""

from collections.abc import Iterable, Mapping

from django.db import transaction
from django.utils import timezone

from audit.models import record
from config.clock import today

from .languages import LANGUAGES, OROMO
from .models import Batch, Message, MessageBody
from .sms import plain, too_long


class NotAllowed(Exception):
    """This can't be done now. The message says why, for the officer to read."""


def _open(message: Message) -> Message:
    """Lock the message, and refuse once its batch has been sent."""
    batch = Batch.objects.select_for_update().get(pk=message.batch_id)
    if batch.is_sent:
        raise NotAllowed("These messages were already sent, so they can't be changed.")
    fresh = Message.objects.select_for_update().get(pk=message.pk)
    fresh.batch = batch
    return fresh


def _decide(message: Message, status: str, user, reason: str = "") -> None:
    message.status = status
    message.rejection_reason = reason
    decided = status != Message.Status.WAITING
    message.decided_by = user if decided else None
    message.decided_at = timezone.now() if decided else None
    message.save()
    _update_status(message.batch)


def _update_status(batch: Batch) -> None:
    statuses = set(batch.messages.values_list("status", flat=True))
    if Message.Status.WAITING not in statuses and Message.Status.APPROVED in statuses:
        batch.status = Batch.Status.APPROVED
    else:
        batch.status = Batch.Status.IN_REVIEW
    batch.save(update_fields=["status"])


@transaction.atomic
def approve(message: Message, user) -> Message:
    message = _open(message)
    for body in message.bodies.all():
        if problems := too_long(body.text, body.language):
            raise NotAllowed(f"{body.get_language_display()}: {problems[0]} Shorten it first.")
    if message.status != Message.Status.APPROVED:
        _decide(message, Message.Status.APPROVED, user)
        record(
            user,
            "message.approved",
            f"Approved {message}",
            message=message.pk,
            texts={body.language: body.text for body in message.bodies.all()},
        )
    return message


@transaction.atomic
def reject(message: Message, user, reason: str) -> Message:
    reason = reason.strip()
    if not reason:
        raise NotAllowed("Say why the message is rejected.")
    message = _open(message)
    _decide(message, Message.Status.REJECTED, user, reason[:300])
    record(user, "message.rejected", f"Rejected {message}: {reason}", message=message.pk)
    return message


@transaction.atomic
def reopen(message: Message, user) -> Message:
    message = _open(message)
    if message.status != Message.Status.WAITING:
        _decide(message, Message.Status.WAITING, user)
        record(user, "message.reopened", f"Took back the decision on {message}", message=message.pk)
    return message


@transaction.atomic
def edit(message: Message, user, texts: Mapping[str, str]) -> Message:
    """Save new words. The message then has to be approved again."""
    message = _open(message)
    changes = {}
    for body in message.bodies.all():
        words = clean_words(texts.get(body.language, body.text), body.language)
        if words != body.text:
            changes[body.language] = {"before": body.text, "after": words}
            body.text, body.edited_by, body.edited_at = words, user, timezone.now()
            body.save()
    if changes:
        _decide(message, Message.Status.WAITING, user)
        languages = " and ".join(LANGUAGES[language] for language in changes)
        record(
            user,
            "message.edited",
            f"Changed the {languages} words of {message}",
            message=message.pk,
            changes=changes,
        )
    return message


def clean_words(words: str, language: str) -> str:
    """Tidy an officer's words and refuse what can't be sent as an SMS."""
    words = plain(words) if language == OROMO else " ".join(words.split())
    if not words:
        raise NotAllowed(f"{LANGUAGES[language]}: the message can't be empty.")
    if problems := too_long(words, language):
        raise NotAllowed(f"{LANGUAGES[language]}: {problems[0]}")
    return words


@transaction.atomic
def approve_waiting(batch: Batch, user, woredas) -> int:
    """Approve every message that's still waiting, in the woredas this officer may decide on."""
    waiting = batch.messages.filter(status=Message.Status.WAITING, woreda__in=woredas)
    messages = list(waiting.select_related("woreda"))
    for message in messages:
        approve(message, user)
    return len(messages)


@transaction.atomic
def add_official_warning(
    user, zone, woredas: Iterable, topic, source, reference, start, end, texts: Mapping[str, str]
) -> Batch:
    """Pass on a warning from an official source, in the officer's own words."""
    words = {language: clean_words(texts[language], language) for language in LANGUAGES}
    batch = Batch.objects.create(
        zone=zone,
        kind=Batch.Kind.OFFICIAL,
        day=today(),
        topic=topic,
        source=source,
        reference=reference,
    )
    for woreda in woredas:
        message = Message.objects.create(
            batch=batch,
            woreda=woreda,
            product=Message.OFFICIAL,
            start=start,
            end=end,
            reason=f"{batch.get_topic_display()}, from {source} ({reference})",
            is_official=True,
        )
        for language, text in words.items():
            MessageBody.objects.create(message=message, language=language, text=text, original=text)
    record(
        user,
        "warning.added",
        f"Added an official warning ({batch.get_topic_display().lower()}) from {source}, "
        f"{reference}, for {', '.join(woreda.name_en for woreda in woredas)}",
        batch=batch.pk,
        texts=words,
    )
    return batch
