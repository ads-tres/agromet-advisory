"""Slow down password guessing, on the dashboard and in the admin."""

from datetime import timedelta
from math import ceil

from django.contrib.auth.backends import ModelBackend
from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.core.exceptions import PermissionDenied
from django.dispatch import receiver
from django.utils import timezone

from .models import LoginFailure

COUNT_FOR = timedelta(minutes=15)
WAIT = timedelta(minutes=5)
MOST_PER_NAME = 5
MOST_PER_ADDRESS = 30  # an office shares one address, so this is higher


def minutes_to_wait(username: str, ip: str | None) -> int:
    """0 when a login may be tried now."""
    now = timezone.now()
    recent = LoginFailure.objects.filter(at__gte=now - COUNT_FOR).order_by("-at")
    for failures, most in (
        (recent.filter(username=username.lower()), MOST_PER_NAME),
        (recent.filter(ip=ip) if ip else recent.none(), MOST_PER_ADDRESS),
    ):
        times = list(failures.values_list("at", flat=True)[:most])
        if len(times) == most and times[0] + WAIT > now:
            return ceil((times[0] + WAIT - now).total_seconds() / 60)
    return 0


def _address(request) -> str | None:
    return request.META.get("REMOTE_ADDR") if request else None


class ThrottledBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        if minutes_to_wait(username or "", _address(request)):
            raise PermissionDenied
        return super().authenticate(request, username=username, password=password, **kwargs)


@receiver(user_login_failed)
def _remember(credentials, request=None, **kwargs):
    username, ip = (credentials.get("username") or "").lower()[:150], _address(request)
    # Tries during the wait don't count, or a stranger could keep an officer locked out.
    if not minutes_to_wait(username, ip):
        LoginFailure.objects.create(username=username, ip=ip)
    LoginFailure.objects.filter(at__lt=timezone.now() - COUNT_FOR).delete()


@receiver(user_logged_in)
def _forget(user, **kwargs):
    LoginFailure.objects.filter(username=user.get_username().lower()).delete()
