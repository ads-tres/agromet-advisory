"""Who may do what on the dashboard."""

from django.conf import settings
from django.db import models

from geo.models import Woreda, Zone


class Officer(models.Model):
    class Role(models.TextChoices):
        WOREDA = "woreda", "Woreda officer"
        ZONE = "zone", "Zone officer"
        ADMIN = "admin", "Administrator"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="officer"
    )
    role = models.CharField(
        max_length=10,
        choices=Role,
        help_text="A woreda officer checks one woreda's messages. A zone officer checks the "
        "whole zone and sends. An administrator can do everything.",
    )
    woreda = models.ForeignKey(
        Woreda, on_delete=models.PROTECT, null=True, blank=True, help_text="For woreda officers"
    )
    zone = models.ForeignKey(
        Zone, on_delete=models.PROTECT, null=True, blank=True, help_text="For zone officers"
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(role="woreda", woreda__isnull=False, zone__isnull=True)
                | models.Q(role="zone", zone__isnull=False, woreda__isnull=True)
                | models.Q(role="admin", zone__isnull=True, woreda__isnull=True),
                name="officer_has_the_right_place",
                violation_error_message="A woreda officer needs a woreda, a zone officer needs a "
                "zone, and an administrator needs neither.",
            )
        ]

    def __str__(self) -> str:
        return f"{self.user}, {self.get_role_display().lower()}"

    @classmethod
    def of(cls, user) -> "Officer | None":
        """This user's role. A superuser without one counts as an administrator."""
        found = cls.objects.filter(user=user).select_related("woreda", "zone").first()
        return found or (cls(user=user, role=cls.Role.ADMIN) if user.is_superuser else None)

    @property
    def place(self) -> str:
        if self.role == self.Role.WOREDA:
            return f"{self.woreda} woreda"
        return f"{self.zone} zone" if self.role == self.Role.ZONE else "All zones"

    @property
    def can_send(self) -> bool:
        return self.role != self.Role.WOREDA

    def woredas(self):
        """The woredas whose messages and farmers this officer looks after."""
        covered = Woreda.objects.for_farmers()
        if self.role == self.Role.WOREDA:
            return covered.filter(pk=self.woreda_id)
        if self.role == self.Role.ZONE:
            return covered.filter(zone=self.zone_id)
        return covered

    def zones(self):
        return Zone.objects.filter(woredas__in=self.woredas()).distinct()


class LoginFailure(models.Model):
    """A wrong password. Kept for a short time, to slow down guessing."""

    username = models.CharField(max_length=150, db_index=True)
    ip = models.GenericIPAddressField(null=True, db_index=True)
    at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"{self.username} at {self.at}"
