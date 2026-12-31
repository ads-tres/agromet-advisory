"""Who did what, and when. Entries are only ever added."""

from django.conf import settings
from django.db import models


class LogIsPermanent(Exception):
    """Someone tried to change or remove a log entry."""


class EntryQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise LogIsPermanent("Log entries can't be changed.")

    def delete(self):
        raise LogIsPermanent("Log entries can't be deleted.")


class Entry(models.Model):
    at = models.DateTimeField(auto_now_add=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, related_name="+"
    )
    who = models.CharField(max_length=150, help_text="The name at the time")
    action = models.CharField(max_length=40)
    summary = models.TextField()
    data = models.JSONField(default=dict)

    objects = EntryQuerySet.as_manager()

    class Meta:
        ordering = ["-id"]
        verbose_name_plural = "entries"

    def __str__(self) -> str:
        return f"{self.who}: {self.summary}"

    def save(self, *args, **kwargs):
        if self.pk:
            raise LogIsPermanent("Log entries can't be changed.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise LogIsPermanent("Log entries can't be deleted.")


def record(user, action: str, summary: str, **data) -> Entry:
    """Add an entry. Leave out the user when the system did it by itself."""
    who = (user.get_full_name() or user.get_username()) if user else "The system"
    return Entry.objects.create(user=user, who=who, action=action, summary=summary, data=data)
