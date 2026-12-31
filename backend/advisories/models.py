"""The rule settings, the farming calendar and the texts of the messages."""

import re
from dataclasses import fields

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models, transaction

from geo.models import Named, Woreda, Zone

from .engine import Product, Stage, Thresholds
from .engine.calendar import YearlyPeriod
from .languages import LANGUAGES
from .sms import describe, too_long


class ThresholdSet(models.Model):
    """The numbers the rules use. One set is in use at a time; old ones are kept."""

    version = models.CharField(max_length=40, unique=True)
    in_use = models.BooleanField(default=False)
    source = models.TextField(help_text="Where the numbers come from")
    approved_by = models.CharField(max_length=120, blank=True)
    approved_on = models.DateField(null=True, blank=True)

    rainy_day_mm = models.FloatField("a rainy day has at least (mm)")

    heavy_rain_mm = models.FloatField("heavy rain is more than (mm in a day)")
    heavy_rain_lookahead_days = models.PositiveSmallIntegerField("look ahead (days)")

    onset_total_mm = models.FloatField("rain that starts the season (mm)")
    onset_days = models.PositiveSmallIntegerField("within (days)")
    onset_rainy_days = models.PositiveSmallIntegerField("on at least (rainy days)")
    onset_max_dry_days = models.PositiveSmallIntegerField("then no dry stretch over (days)")
    onset_check_days = models.PositiveSmallIntegerField("in the following (days)")
    onset_lookahead_days = models.PositiveSmallIntegerField("look ahead (days)")

    dry_spell_days = models.PositiveSmallIntegerField("a dry spell is at least (days)")
    dry_spell_lookahead_days = models.PositiveSmallIntegerField("starts within (days)")

    harvest_dry_days = models.PositiveSmallIntegerField("harvesting needs at least (dry days)")
    harvest_lookahead_days = models.PositiveSmallIntegerField("starts within (days)")

    wet_week_from_days = models.PositiveSmallIntegerField("a wet week has at least (rainy days)")
    dry_week_up_to_days = models.PositiveSmallIntegerField("a dry week has at most (rainy days)")
    drier_below_percent = models.FloatField("drier than usual below (% of usual)")
    wetter_above_percent = models.FloatField("wetter than usual above (% of usual)")
    compare_from_week_mm = models.FloatField("compare only when usual is at least (mm a week)")

    likely_from_percent = models.PositiveSmallIntegerField('"likely" from a chance of (%)')
    very_likely_from_percent = models.PositiveSmallIntegerField('"very likely" from (%)')
    min_known_percent = models.PositiveSmallIntegerField(
        "days of the season that must be known (%)"
    )

    class Meta:
        ordering = ["-id"]
        verbose_name = "rule settings"
        verbose_name_plural = "rule settings"
        constraints = [
            models.UniqueConstraint(
                fields=["in_use"], condition=models.Q(in_use=True), name="one_set_in_use"
            )
        ]

    def __str__(self) -> str:
        return self.version

    @transaction.atomic
    def save(self, *args, **kwargs):
        if self.in_use:
            ThresholdSet.objects.exclude(pk=self.pk).filter(in_use=True).update(in_use=False)
        super().save(*args, **kwargs)

    def validate_constraints(self, exclude=None):
        # Putting a new set in use takes the old one out, so that isn't a mistake in a form.
        super().validate_constraints(exclude={*(exclude or ()), "in_use"})

    def as_thresholds(self) -> Thresholds:
        return Thresholds(**{field.name: getattr(self, field.name) for field in fields(Thresholds)})


class YearlyWindow(models.Model):
    """A part of the year that comes back every year. It may cross into January."""

    start_month = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(12)]
    )
    start_day = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(31)]
    )
    end_month = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(12)]
    )
    end_day = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(31)]
    )

    class Meta:
        abstract = True

    @property
    def period(self) -> YearlyPeriod:
        return YearlyPeriod(self.start_month, self.start_day, self.end_month, self.end_day)


class Season(Named, YearlyWindow):
    """Belg, Kiremt and Bega. A zone's own dates win over the national ones."""

    zone = models.ForeignKey(
        Zone,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="seasons",
        help_text="Empty: the whole country",
    )
    is_rainy = models.BooleanField("rainy season", default=True)

    class Meta:
        ordering = ["zone", "start_month"]
        constraints = [
            models.UniqueConstraint(
                fields=["zone", "name_en"], name="one_season_per_zone", nulls_distinct=False
            )
        ]

    def __str__(self) -> str:
        return f"{self.name_en}, {self.zone}" if self.zone_id else self.name_en


class Crop(Named):
    class Meta(Named.Meta):
        constraints = [models.UniqueConstraint(fields=["name_en"], name="one_crop_name")]


class CropWindow(YearlyWindow):
    """When a crop is planted, grows or is harvested in a zone."""

    class Stages(models.TextChoices):
        PLANTING = Stage.PLANTING, "Planting"
        GROWING = Stage.GROWING, "Growing"
        HARVEST = Stage.HARVEST, "Harvest"

    zone = models.ForeignKey(Zone, on_delete=models.CASCADE, related_name="crop_windows")
    crop = models.ForeignKey(Crop, on_delete=models.PROTECT, related_name="windows")
    stage = models.CharField(max_length=10, choices=Stages)
    source = models.CharField(max_length=250)
    approved_by = models.CharField(
        max_length=120, blank=True, help_text="Empty: a sample, not approved"
    )

    class Meta:
        ordering = ["zone", "crop", "start_month"]
        constraints = [
            models.UniqueConstraint(
                fields=["zone", "crop", "stage"], name="one_window_per_crop_and_stage"
            )
        ]

    def __str__(self) -> str:
        return f"{self.crop}, {self.get_stage_display().lower()}, {self.zone}"

    @property
    def is_approved(self) -> bool:
        return bool(self.approved_by)

    def clean(self):
        if self.approved_by and self.source.lower().startswith("sample"):
            raise ValidationError({"source": "Name the office or document that gave these dates."})


class MessageText(models.Model):
    """One piece of a message in one language.

    A message is put together from a statement ("heavy rain is expected"), an
    action ("clean the drains"), a few words, and the frame of its channel. So
    each piece is translated and checked only once.
    """

    class Kind(models.TextChoices):
        STATEMENT = "statement", "Statement"
        ACTION = "action", "Action"
        WORD = "word", "Word"
        FRAME = "frame", "Frame"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        REVIEWED = "reviewed", "Reviewed"

    # The blanks each kind may use. A frame must use all of its own.
    BLANKS = {
        "statement": {"days", "count", "season"},
        "action": set(),
        "word": set(),
        "sms": {"woreda", "statement", "confidence", "action", "source"},
        "voice": {"woreda", "statement", "confidence", "action", "source"},
        "radio_line": {"woreda", "statement", "confidence", "action"},
        "radio_opening": {"zone"},
        "radio_closing": {"source"},
    }

    kind = models.CharField(max_length=10, choices=Kind)
    key = models.CharField(max_length=30)
    language = models.CharField(max_length=2, choices=list(LANGUAGES.items()))
    text = models.TextField()
    meaning = models.TextField("meaning in English")

    status = models.CharField(max_length=10, choices=Status, default=Status.DRAFT)
    reviewed_by = models.CharField("checked by", max_length=120, blank=True)
    reviewed_on = models.DateField("checked on", null=True, blank=True)

    source = models.CharField(
        "source of the advice", max_length=200, blank=True, help_text="Needed for actions"
    )
    source_url = models.URLField("link to the source", blank=True, max_length=300)
    approved_by = models.CharField(
        "advice approved by",
        max_length=120,
        blank=True,
        help_text="The office that approved this advice for the zone. Needed for actions.",
    )

    class Meta:
        ordering = ["kind", "key", "language"]
        verbose_name = "message text"
        constraints = [
            models.UniqueConstraint(
                fields=["kind", "key", "language"], name="one_text_per_language"
            )
        ]

    def __str__(self) -> str:
        return f"{self.get_kind_display()}: {self.key} ({self.get_language_display()})"

    def save(self, *args, **kwargs):
        """Changing the words always sends the text back to Draft."""
        before = MessageText.objects.filter(pk=self.pk).values_list("text", flat=True).first()
        if before is not None and before != self.text:
            self.status = self.Status.DRAFT
            self.reviewed_by, self.reviewed_on = "", None
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = {
                    *kwargs["update_fields"],
                    "status",
                    "reviewed_by",
                    "reviewed_on",
                }
        super().save(*args, **kwargs)

    def clean(self):
        used = set(re.findall(r"\{(.*?)\}", self.text))
        allowed = self.BLANKS.get(self.key if self.kind == self.Kind.FRAME else self.kind, set())
        if wrong := used - allowed:
            raise ValidationError({"text": f"These blanks can't be used here: {_blanks(wrong)}"})
        if self.kind == self.Kind.FRAME and (missing := allowed - used):
            raise ValidationError({"text": f"These blanks are missing: {_blanks(missing)}"})
        if self.status == self.Status.REVIEWED and not (self.reviewed_by and self.reviewed_on):
            raise ValidationError({"reviewed_by": "Say who checked this text, and when."})
        if self.kind == self.Kind.ACTION and not self.source:
            raise ValidationError({"source": "Say where this advice comes from."})

    @property
    def is_reviewed(self) -> bool:
        return self.status == self.Status.REVIEWED


class Batch(models.Model):
    """Messages that are checked and sent together: a zone's week, or an alert."""

    class Kind(models.TextChoices):
        WEEKLY = "weekly", "Weekly messages"
        URGENT = "urgent", "Heavy rain alert"
        OFFICIAL = "official", "Official warning"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        IN_REVIEW = "in_review", "In review"
        APPROVED = "approved", "Approved"
        SENT = "sent", "Sent"

    class Topic(models.TextChoices):
        PEST = "pest", "Pest or crop disease"
        HAIL = "hail", "Hail"
        WEATHER = "weather", "Other EMI warning"

    zone = models.ForeignKey(Zone, on_delete=models.PROTECT, related_name="batches")
    kind = models.CharField(max_length=10, choices=Kind)
    day = models.DateField(help_text="The day the messages were made, usually a Monday")
    status = models.CharField(max_length=10, choices=Status, default=Status.DRAFT)
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    sent_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )

    # Only for official warnings, which an officer types in.
    topic = models.CharField(max_length=10, choices=Topic, blank=True)
    source = models.CharField("who issued it", max_length=200, blank=True)
    reference = models.CharField("letter, bulletin or link", max_length=300, blank=True)

    class Meta:
        ordering = ["-day", "-id"]
        verbose_name_plural = "batches"
        constraints = [
            models.UniqueConstraint(
                fields=["zone", "kind", "day"],
                condition=~models.Q(kind="official"),
                name="one_automatic_batch_per_day",
            ),
            models.CheckConstraint(
                condition=~models.Q(kind="official")
                | (~models.Q(source="") & ~models.Q(reference="")),
                name="official_warnings_name_their_source",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.get_kind_display()}, {self.zone}, {self.day}"

    @property
    def is_sent(self) -> bool:
        return self.status == self.Status.SENT


class Message(models.Model):
    """What farmers in one woreda will be told, in every language."""

    OFFICIAL = "official"

    class Status(models.TextChoices):
        WAITING = "waiting", "Waiting"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    batch = models.ForeignKey(Batch, on_delete=models.CASCADE, related_name="messages")
    woreda = models.ForeignKey(Woreda, on_delete=models.PROTECT, related_name="messages")
    product = models.CharField(
        max_length=20,
        choices=[
            (Product.HEAVY_RAIN, "Heavy rain"),
            (Product.RAIN_ONSET, "Start of the rains"),
            (Product.DRY_SPELL, "Dry spell"),
            (Product.HARVEST_WINDOW, "Harvest time"),
            (Product.WEEKLY_OUTLOOK, "Week ahead"),
            (OFFICIAL, "Official warning"),
        ],
    )
    start = models.DateField()
    end = models.DateField()
    confidence = models.CharField(max_length=12, blank=True)
    action = models.CharField(max_length=30, blank=True)
    evidence = models.JSONField(default=dict)
    reason = models.TextField(blank=True, help_text="Why the rules made this message")
    is_official = models.BooleanField(default=False, help_text="Based on EMI's own forecast")

    status = models.CharField(max_length=10, choices=Status, default=Status.WAITING)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["woreda__name_en"]
        constraints = [
            models.UniqueConstraint(fields=["batch", "woreda"], name="one_message_per_woreda")
        ]

    def __str__(self) -> str:
        return f"{self.get_product_display()}, {self.woreda}"

    def blockers(self) -> list[str]:
        """Everything that stops this message from going to real people."""
        found = []
        for body in self.bodies.all():
            found += [problem for problem in body.blockers() if problem not in found]
        return found


class MessageBody(models.Model):
    """The words of a message in one language."""

    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name="bodies")
    language = models.CharField(max_length=2, choices=list(LANGUAGES.items()))
    text = models.TextField()
    original = models.TextField(help_text="As the system wrote it")
    pieces = models.JSONField(default=list, help_text="The message texts it was made from")
    edited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    edited_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["language"]
        verbose_name_plural = "message bodies"
        constraints = [
            models.UniqueConstraint(fields=["message", "language"], name="one_body_per_language")
        ]

    def __str__(self) -> str:
        return f"{self.message} ({self.get_language_display()})"

    @property
    def size(self) -> str:
        return describe(self.text, self.language)

    @property
    def was_edited(self) -> bool:
        return self.text != self.original

    def blockers(self) -> list[str]:
        """An officer's edit doesn't replace the check by a speaker of the language."""
        pieces = MessageText.objects.filter(pk__in=self.pieces)
        return blockers(pieces) + too_long(self.text, self.language)


def blockers(pieces) -> list[str]:
    """Why texts made from these pieces can't go to real people yet."""
    pieces = list({piece.pk: piece for piece in pieces}.values())
    drafts = sorted(str(piece) for piece in pieces if not piece.is_reviewed)
    unapproved = sorted(
        str(p) for p in pieces if p.kind == MessageText.Kind.ACTION and not p.approved_by
    )
    found = []
    if drafts:
        found.append("Not checked by a speaker yet: " + ", ".join(drafts))
    if unapproved:
        found.append("Advice not approved yet: " + ", ".join(unapproved))
    return found


def in_short(problems: list[str]) -> str:
    """All blockers of many messages in half a sentence, for officers."""
    found, parts = " ".join(problems), []
    if "Not checked" in found:
        parts.append("the words haven't been checked by a speaker")
    if "not approved" in found:
        parts.append("the advice hasn't been approved by the agriculture office")
    if "Too long" in found or "Replace" in found:
        parts.append("some messages are too long")
    return " and ".join(parts)


def _blanks(names: set[str]) -> str:
    return ", ".join(f"{{{name}}}" for name in sorted(names))
