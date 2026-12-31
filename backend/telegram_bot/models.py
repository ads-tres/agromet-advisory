"""Development agents on Telegram, what they see in the field, and voice notes for them."""

import secrets
import uuid
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.contrib.gis.db import models
from django.utils import timezone

from advisories.languages import LANGUAGES
from advisories.models import Crop, Message
from geo.models import Woreda

BOT_LANGUAGES = [*LANGUAGES.items(), ("en", "English")]
# Easy to read out on the phone: no 0 and O, no 1 and I.
CODE_LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_DAYS = 7


class Agent(models.Model):
    """A development agent. Linked to Telegram once they've used their code."""

    name = models.CharField(max_length=120)
    woreda = models.ForeignKey(Woreda, on_delete=models.PROTECT, related_name="agents")
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, related_name="+"
    )

    code = models.CharField(max_length=8, unique=True, null=True, editable=False)  # noqa: DJ001
    code_until = models.DateTimeField(null=True, editable=False)
    telegram_id = models.BigIntegerField(unique=True, null=True, editable=False)
    linked_at = models.DateTimeField(null=True, editable=False)
    language = models.CharField(max_length=2, choices=BOT_LANGUAGES, default="om")
    # Where the agent is in a conversation, so that a restart loses nothing.
    state = models.JSONField(default=dict, editable=False)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name

    def new_code(self) -> str:
        """A code that works once, for a week."""
        self.code = "".join(secrets.choice(CODE_LETTERS) for _ in range(8))
        self.code_until = timezone.now() + timedelta(days=CODE_DAYS)
        self.save(update_fields=["code", "code_until"])
        return self.code


def photo_path(report, filename: str) -> str:
    """A name that nobody can guess and that says nothing."""
    return f"field-reports/{uuid.uuid4().hex}.jpg"


class FieldReport(models.Model):
    class Kind(models.TextChoices):
        RAIN = "rain", "Rain"
        PLANTING = "planting", "Planting"
        PEST = "pest", "Pest or disease"

    class Status(models.TextChoices):
        NEW = "new", "New"
        CHECKED = "checked", "Checked"
        PASSED_ON = "passed_on", "Passed on"

    class Rain(models.TextChoices):
        NONE = "none", "No rain"
        LITTLE = "little", "A little rain"
        GOOD = "good", "Good rain"
        HEAVY = "heavy", "Heavy rain with damage"

    agent = models.ForeignKey(Agent, on_delete=models.PROTECT, related_name="reports")
    woreda = models.ForeignKey(Woreda, on_delete=models.PROTECT, related_name="field_reports")
    kind = models.CharField(max_length=10, choices=Kind)
    created_at = models.DateTimeField(auto_now_add=True)

    rain = models.CharField(max_length=10, choices=Rain, blank=True)
    crop = models.ForeignKey(Crop, on_delete=models.PROTECT, null=True, blank=True)
    planted_percent = models.PositiveSmallIntegerField(null=True, blank=True)
    photo = models.FileField(upload_to=photo_path, blank=True)
    place = models.CharField(max_length=120, blank=True)
    point = models.PointField(srid=4326, null=True, blank=True)
    note = models.TextField(blank=True)

    status = models.CharField(max_length=10, choices=Status, default=Status.NEW)
    passed_to = models.CharField(max_length=200, blank=True)
    handled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    handled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self) -> str:
        return f"{self.get_kind_display()}, {self.woreda}, {self.created_at:%Y-%m-%d}"

    @property
    def what(self) -> str:
        """The report in a few words. For a pest, only the crop: we never say which pest."""
        if self.kind == self.Kind.RAIN:
            return self.get_rain_display()
        crop = str(self.crop) if self.crop else "Another crop"
        if self.kind == self.Kind.PLANTING:
            return f"{crop}: {self.planted_percent}% of the land planted"
        return f"{crop}: possible pest or disease"


def voice_path(note, filename: str) -> str:
    return f"voice-notes/{uuid.uuid4().hex}{Path(filename).suffix.lower()}"


class VoiceNote(models.Model):
    """A message read aloud, for agents to play to farmers."""

    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name="voice_notes")
    language = models.CharField(max_length=2, choices=list(LANGUAGES.items()))
    file = models.FileField(upload_to=voice_path)
    added_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, related_name="+"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["message", "language"], name="one_voice_note")
        ]

    def __str__(self) -> str:
        return f"{self.message}, {self.get_language_display()}"
