"""Every SMS that goes out or comes in."""

import uuid

from django.conf import settings
from django.db import models

from advisories.languages import LANGUAGES
from advisories.models import Message
from farmers.models import Farmer


class OutboundMessage(models.Model):
    """One message to one farmer. There's never a second one, so trying again is safe."""

    class Status(models.TextChoices):
        QUEUED = "queued", "Waiting to be sent"
        SENDING = "sending", "Being sent"
        SENT = "sent", "Sent"
        DELIVERED = "delivered", "Delivered"
        FAILED = "failed", "Failed"
        UNSURE = "unsure", "Not sure whether it was sent"
        SKIPPED = "skipped", "Not allowed"

    # Shown to the SMS company in delivery reports instead of anything about the farmer.
    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    message = models.ForeignKey(Message, on_delete=models.PROTECT, related_name="outbound")
    # Empty after the farmer's data is deleted. What stays then is a count.
    farmer = models.ForeignKey(
        Farmer, on_delete=models.SET_NULL, null=True, related_name="outbound"
    )
    language = models.CharField(max_length=2, choices=list(LANGUAGES.items()))
    gender = models.CharField(max_length=10, blank=True)
    is_youth = models.BooleanField(null=True)

    status = models.CharField(max_length=10, choices=Status, default=Status.QUEUED)
    gateway = models.CharField(max_length=20, blank=True)
    gateway_id = models.CharField(max_length=100, blank=True)
    note = models.CharField(max_length=300, blank=True, help_text="Why it failed, if it did")
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    useful = models.BooleanField(null=True, blank=True, help_text="The farmer's answer: 1 or 2")

    class Meta:
        ordering = ["-id"]
        constraints = [
            models.UniqueConstraint(fields=["message", "farmer"], name="one_sms_per_farmer")
        ]
        indexes = [models.Index(fields=["message", "status"])]

    def __str__(self) -> str:
        return f"SMS {self.pk}: {self.get_status_display().lower()}"


class InboundMessage(models.Model):
    """What a farmer wrote back."""

    class Kind(models.TextChoices):
        USEFUL = "useful", "Useful"
        NOT_USEFUL = "not_useful", "Not useful"
        STOP = "stop", "Stop"
        OTHER = "other", "Something else"

    farmer = models.ForeignKey(
        Farmer, on_delete=models.CASCADE, null=True, blank=True, related_name="inbound"
    )
    about = models.ForeignKey(
        OutboundMessage, on_delete=models.SET_NULL, null=True, blank=True, related_name="replies"
    )
    kind = models.CharField(max_length=12, choices=Kind)
    text = models.TextField(blank=True, help_text="Phone numbers in it are hidden")
    received_at = models.DateTimeField(auto_now_add=True)
    read_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-received_at", "-id"]

    def __str__(self) -> str:
        return f"{self.get_kind_display()}, {self.received_at:%Y-%m-%d}"
