"""Addresses for the SMS company, and the officers' page with farmers' replies."""

import json
import logging
from uuid import UUID

from django.conf import settings
from django.core.paginator import Paginator
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods, require_POST

from dashboard.access import officer_page

from .delivery import report
from .models import InboundMessage
from .replies import receive

logger = logging.getLogger("agromet.sms")


def _only_with_secret(secret: str) -> None:
    """Without the right secret, the address doesn't exist."""
    expected = settings.SMS_WEBHOOK_SECRET
    if not expected or not constant_time_compare(secret, expected):
        raise Http404


def _fields(request) -> dict[str, str]:
    """Everything that was sent, whether in the address, a form or JSON."""
    found = {**request.GET.dict(), **request.POST.dict()}
    if request.content_type == "application/json" and request.body:
        try:
            data = json.loads(request.body)
        except ValueError:
            data = {}
        if isinstance(data, dict):
            found |= {name: str(value) for name, value in data.items()}
    return {name.lower(): value for name, value in found.items()}


def _first(fields: dict[str, str], *names: str) -> str:
    return next((fields[name] for name in names if fields.get(name)), "")


@csrf_exempt
@require_http_methods(["GET", "POST"])
def delivery(request, secret: str, reference: UUID):
    _only_with_secret(secret)
    word = _first(_fields(request), "status", "delivery_status", "state")
    if not report(str(reference), word):
        logger.warning("A delivery report for an SMS we don't know")
    return HttpResponse("ok")


@csrf_exempt
@require_http_methods(["GET", "POST"])
def incoming(request, secret: str):
    _only_with_secret(secret)
    fields = _fields(request)
    phone = _first(fields, "from", "sender", "phone", "msisdn")
    text = _first(fields, "message", "text", "content")
    if not text:
        return HttpResponse("No message", status=400)
    receive(phone, text)
    return HttpResponse("ok")


@officer_page
def replies(request):
    """What farmers wrote apart from 1, 2 and stop."""
    mine = InboundMessage.objects.filter(
        kind=InboundMessage.Kind.OTHER,
        farmer__household__kebele__woreda__in=request.officer.woredas(),
    ).select_related("farmer__household__kebele__woreda", "read_by")
    waiting = mine.filter(read_at__isnull=True)
    context = {
        "waiting": waiting,
        "page": Paginator(mine.exclude(read_at__isnull=True), 50).get_page(request.GET.get("page")),
    }
    return render(request, "messaging/replies.html", context)


@require_POST
@officer_page
def mark_read(request, pk: int):
    mine = InboundMessage.objects.filter(
        farmer__household__kebele__woreda__in=request.officer.woredas()
    )
    reply = get_object_or_404(mine, pk=pk)
    if reply.read_at is None:
        reply.read_by, reply.read_at = request.user, timezone.now()
        reply.save(update_fields=["read_by", "read_at"])
    return redirect("replies")
