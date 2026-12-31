"""Officers' pages for development agents, their field reports and voice notes."""

import csv

from django.conf import settings
from django.contrib import messages as notices
from django.core.paginator import Paginator
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from advisories.engine import Advisory
from advisories.languages import LANGUAGES
from advisories.messages import VOICE
from advisories.messages import render as render_message
from advisories.models import Message
from audit.models import record
from dashboard.access import officer_page

from .forms import AgentForm, PassOnForm, VoiceForm
from .models import CODE_DAYS, Agent, FieldReport, VoiceNote

# --- Agents ----------------------------------------------------------------------------


def _agent(request, pk: int) -> Agent:
    return get_object_or_404(Agent, pk=pk, woreda__in=request.officer.woredas())


@officer_page
def agents(request):
    form = AgentForm(request.POST or None, officer=request.officer)
    if request.method == "POST" and form.is_valid():
        agent = Agent.objects.create(**form.cleaned_data, created_by=request.user)
        record(request.user, "agent.added", f"Added the agent {agent.name} in {agent.woreda}")
        return _with_code(request, agent)
    mine = Agent.objects.filter(woreda__in=request.officer.woredas()).select_related("woreda")
    return render(request, "telegram_bot/agents.html", {"agents": mine, "form": form})


def _with_code(request, agent: Agent):
    """The code is shown this once. A lost one is replaced, not looked up."""
    code, username = agent.new_code(), settings.TELEGRAM_BOT_USERNAME
    link = f"https://t.me/{username}?start={code}" if username else ""
    context = {"agent": agent, "code": code, "link": link, "days": CODE_DAYS}
    response = render(request, "telegram_bot/code.html", context)
    response["Cache-Control"] = "no-store"
    return response


@require_POST
@officer_page
def new_code(request, pk: int):
    agent = _agent(request, pk)
    record(request.user, "agent.code", f"Made a new code for the agent {agent.name}")
    return _with_code(request, agent)


@require_POST
@officer_page
def switch(request, pk: int):
    """Take away an agent's access, or give it back."""
    agent = _agent(request, pk)
    agent.is_active, agent.state = not agent.is_active, {}
    if not agent.is_active:
        agent.code = agent.code_until = None
    agent.save()
    what = "Gave access back to" if agent.is_active else "Took away the access of"
    record(request.user, "agent.switched", f"{what} the agent {agent.name}")
    return redirect("agents")


# --- Field reports ---------------------------------------------------------------------


def _reports(request):
    mine = FieldReport.objects.filter(woreda__in=request.officer.woredas())
    return mine.select_related("agent", "woreda", "crop", "handled_by")


def _report(request, pk: int) -> FieldReport:
    return get_object_or_404(_reports(request), pk=pk)


@officer_page
def reports(request):
    mine, chosen = _reports(request), request.GET.get("kind", "")
    if chosen in FieldReport.Kind.values:
        mine = mine.filter(kind=chosen)
    context = {
        "page": Paginator(mine, 50).get_page(request.GET.get("page")),
        "chosen": chosen,
        "kinds": FieldReport.Kind.choices,
        "new": mine.filter(status=FieldReport.Status.NEW).count(),
    }
    return render(request, "telegram_bot/reports.html", context)


@officer_page
def report(request, pk: int):
    found = _report(request, pk)
    form = PassOnForm(request.POST if request.POST.get("step") == "pass_on" else None)
    if request.method == "POST":
        if request.POST.get("step") == "checked":
            _handle(request, found, FieldReport.Status.CHECKED)
            return redirect("reports")
        if form.is_valid():
            found.passed_to = form.cleaned_data["passed_to"]
            _handle(request, found, FieldReport.Status.PASSED_ON)
            return redirect("reports")
    return render(request, "telegram_bot/report.html", {"report": found, "form": form})


def _handle(request, found: FieldReport, status: str) -> None:
    found.status, found.handled_by, found.handled_at = status, request.user, timezone.now()
    found.save(update_fields=["status", "handled_by", "handled_at", "passed_to"])
    to = f" to {found.passed_to}" if status == FieldReport.Status.PASSED_ON else ""
    record(
        request.user,
        f"report.{status}",
        f"{found.get_status_display()} the report of {found.agent} in {found.woreda}{to}: "
        f"{found.what}",
        report=found.pk,
    )
    notices.success(request, f"Marked as {found.get_status_display().lower()}.")


@officer_page
def photo(request, pk: int):
    """Photos are only for officers of the woreda, so they have no address of their own."""
    found = _report(request, pk)
    if not found.photo:
        raise Http404
    response = FileResponse(found.photo.open("rb"), content_type="image/jpeg")
    response["Cache-Control"] = "private, max-age=3600"
    return response


@officer_page
def export(request):
    response = HttpResponse("\ufeff", content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="field-reports.csv"'
    sheet = csv.writer(response)
    sheet.writerow(
        ["date", "woreda", "place", "latitude", "longitude", "agent", "kind", "crop", "what"]
        + ["note", "photo", "status", "passed to", "handled by", "handled on"]
    )
    for r in _reports(request).iterator(chunk_size=500):
        sheet.writerow(
            _safe(value)
            for value in [
                f"{timezone.localtime(r.created_at):%Y-%m-%d %H:%M}",
                r.woreda,
                r.place,
                round(r.point.y, 5) if r.point else "",
                round(r.point.x, 5) if r.point else "",
                r.agent,
                r.get_kind_display(),
                r.crop or "",
                r.what,
                r.note,
                "yes" if r.photo else "",
                r.get_status_display(),
                r.passed_to,
                r.handled_by or "",
                f"{timezone.localtime(r.handled_at):%Y-%m-%d %H:%M}" if r.handled_at else "",
            ]
        )
    return response


def _safe(value) -> str:
    """A note that starts like a formula must not run in someone's spreadsheet."""
    text = str(value)
    return f"'{text}" if text[:1] in ("=", "+", "@", "\t") else text


# --- Voice notes -----------------------------------------------------------------------


@officer_page
def voice(request, pk: int):
    """Add a recording of a message, for agents to play to farmers."""
    mine = Message.objects.filter(woreda__in=request.officer.woredas())
    message = get_object_or_404(mine.select_related("batch", "woreda"), pk=pk)
    form = VoiceForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        language = form.cleaned_data["language"]
        VoiceNote.objects.filter(message=message, language=language).delete()
        VoiceNote.objects.create(
            message=message,
            language=language,
            file=form.cleaned_data["file"],
            added_by=request.user,
        )
        name = LANGUAGES[language]
        record(request.user, "voice.added", f"Added a {name} recording of {message}")
        notices.success(request, f"Added the {name} recording. Agents get it with the message.")
        return redirect("voice", pk=pk)
    parts = [
        {"code": code, "name": name, "text": _to_read(message, code)}
        for code, name in LANGUAGES.items()
    ]
    context = {
        "message": message,
        "form": form,
        "parts": parts,
        "has": set(message.voice_notes.values_list("language", flat=True)),
    }
    return render(request, "telegram_bot/voice.html", context)


def _to_read(message: Message, language: str) -> str:
    body = message.bodies.get(language=language)
    if message.product == Message.OFFICIAL or body.was_edited:
        return body.text
    advisory = Advisory(
        message.product,
        message.start,
        message.end,
        message.confidence,
        message.action,
        message.evidence,
    )
    return render_message(
        advisory, message.woreda, language, VOICE, message.batch.day, message.is_official
    ).text
