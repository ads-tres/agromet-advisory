"""Farmers who agreed to get messages, and what they agreed to."""

from django.conf import settings
from django.db import models

from advisories.languages import LANGUAGES
from geo.models import Kebele, Woreda

from .phones import decrypt, encrypt, lookup


class Household(models.Model):
    """One or two people with their own phones, so that women get messages themselves."""

    MOST_PEOPLE = 2

    kebele = models.ForeignKey(Kebele, on_delete=models.PROTECT, related_name="households")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"Household {self.pk}, {self.kebele}"


class FarmerQuerySet(models.QuerySet):
    def in_woredas(self, woredas):
        return self.filter(household__kebele__woreda__in=woredas)

    def reachable(self):
        """Farmers who agreed and haven't stopped."""
        return self.filter(consents__withdrawn_at__isnull=True, consents__isnull=False)

    def with_phone(self, phone: str):
        """By full number, which must already be normalised."""
        return self.filter(phone_hash=lookup(phone))


class Farmer(models.Model):
    class Gender(models.TextChoices):
        WOMAN = "woman", "Woman"
        MAN = "man", "Man"

    household = models.ForeignKey(Household, on_delete=models.CASCADE, related_name="farmers")
    name = models.CharField(max_length=120, blank=True)
    language = models.CharField(max_length=2, choices=list(LANGUAGES.items()))
    gender = models.CharField(max_length=10, choices=Gender, blank=True)
    is_youth = models.BooleanField("15 to 29 years old", null=True, blank=True)
    is_demo = models.BooleanField("made up for a demo", default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    # The number itself is only ever stored encrypted. The hash finds it again,
    # and the last digits let an officer tell two farmers apart.
    phone_secret = models.TextField(editable=False)
    phone_hash = models.CharField(max_length=64, unique=True, editable=False)
    phone_end = models.CharField(max_length=3, editable=False)

    objects = FarmerQuerySet.as_manager()

    class Meta:
        ordering = ["-id"]

    def __str__(self) -> str:
        return f"Farmer {self.pk} ({self.masked_phone})"

    @property
    def phone(self) -> str:
        """The full number. Never log it or put it on a page."""
        return decrypt(self.phone_secret)

    @phone.setter
    def phone(self, number: str) -> None:
        self.phone_secret, self.phone_hash = encrypt(number), lookup(number)
        self.phone_end = number[-3:]

    @property
    def masked_phone(self) -> str:
        return f"ends in {self.phone_end}"

    @property
    def woreda(self) -> Woreda:
        return self.household.kebele.woreda

    @property
    def consent(self) -> "Consent | None":
        """The consent in force, if there is one."""
        return next((c for c in self.consents.all() if c.withdrawn_at is None), None)


class ConsentText(models.Model):
    """The words a farmer agreed to. A new version is a new row; old ones stay as they were."""

    language = models.CharField(max_length=2, choices=list(LANGUAGES.items()))
    version = models.PositiveSmallIntegerField()
    text = models.TextField()
    checked_by = models.CharField(
        max_length=120, blank=True, help_text="A lawyer and a speaker. Empty: a draft"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["language", "-version"]
        constraints = [
            models.UniqueConstraint(fields=["language", "version"], name="one_text_per_version")
        ]

    def __str__(self) -> str:
        return f"{self.get_language_display()}, version {self.version}"


class Consent(models.Model):
    """What one farmer agreed to, when, and who wrote it down."""

    class How(models.TextChoices):
        FORM = "form", "Registration page"
        IMPORT = "import", "List of farmers"
        TELEGRAM = "telegram", "Development agent on Telegram"
        SMS = "sms", "SMS"
        DEMO = "demo", "Made up for a demo"

    farmer = models.ForeignKey(Farmer, on_delete=models.CASCADE, related_name="consents")
    text = models.ForeignKey(ConsentText, on_delete=models.PROTECT, related_name="+")
    given_at = models.DateTimeField()
    how = models.CharField(max_length=10, choices=How)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    withdrawn_at = models.DateTimeField(null=True, blank=True)
    withdrawn_how = models.CharField(max_length=10, choices=How, blank=True)

    class Meta:
        ordering = ["-given_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["farmer"],
                condition=models.Q(withdrawn_at__isnull=True),
                name="one_consent_in_force",
            )
        ]

    def __str__(self) -> str:
        state = "withdrawn" if self.withdrawn_at else "in force"
        return f"Consent of farmer {self.farmer_id}, {state}"


class Leaving(models.Model):
    """How many farmers were deleted, without saying who."""

    woreda = models.ForeignKey(Woreda, on_delete=models.CASCADE, related_name="leavings")
    month = models.DateField(help_text="The first day of the month")
    count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-month"]
        constraints = [
            models.UniqueConstraint(fields=["woreda", "month"], name="one_count_per_month")
        ]

    def __str__(self) -> str:
        return f"{self.woreda}, {self.month:%B %Y}: {self.count}"
