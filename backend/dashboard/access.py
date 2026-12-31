"""Every dashboard page starts here: who is this, and may they see it?"""

from functools import wraps

from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from .models import Officer


def officer_page(view=None, *, senders_only: bool = False):
    """Only for signed-in officers. Sets request.officer."""

    def decorate(function):
        @login_required
        @wraps(function)
        def checked(request, *args, **kwargs):
            officer = Officer.of(request.user)
            if officer is None or (senders_only and not officer.can_send):
                return render(request, "403.html", {"has_role": officer is not None}, status=403)
            request.officer = officer
            return function(request, *args, **kwargs)

        return checked

    return decorate(view) if view else decorate
