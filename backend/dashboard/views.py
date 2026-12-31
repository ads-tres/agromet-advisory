"""The officers' pages. All forms work without JavaScript; HTMX only saves a page load."""

import csv
from dataclasses import fields
from datetime import timedelta

from django.contrib import messages as notices
from django.contrib.auth.views import LoginView
from django.core.paginator import Paginator
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from advisories import sending, workflow
from advisories.engine import Advisory
from advisories.languages import LANGUAGES
from advisories.messages import VOICE, radio_script
from advisories.messages import render as render_message
from advisories.models import Batch, Message, in_short
from advisories.sms import describe, plain, too_long
from audit.models import Entry
from climate.forecasts import source_named
from climate.models import ForecastDay
from climate.summary import summarise
from config.clock import today
from geo.svg import Shape, draw
from messaging.gateways import get_gateway
from telegram_bot.models import Agent, FieldReport

from . import reach
from .access import officer_page
from .charts import week_bars
from .forms import LoginForm, RejectForm, WarningForm, WordsForm


class Login(LoginView):
    template_name = "dashboard/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True


# --- Showing messages ------------------------------------------------------------------


def _forecasts(batch: Batch, woredas) -> dict[int, list[ForecastDay]]:
    """The forecast the messages were made from, by woreda."""
    return {
        woreda.pk: list(ForecastDay.objects.latest_for(woreda, batch.day)[:7]) for woreda in woredas
    }


def _sheet(request, batch: Batch) -> dict:
    """Everything a batch needs to be shown to this officer."""
    woredas = list(request.officer.woredas().filter(zone=batch.zone))
    shown = list(
        batch.messages.filter(woreda__in=woredas)
        .select_related("woreda", "decided_by")
        .prefetch_related("bodies__edited_by")
    )
    forecasts = _forecasts(batch, [message.woreda for message in shown])
    credits = {day.source for days in forecasts.values() for day in days[:1]}
    has_message = {message.woreda_id for message in shown}
    return {
        "batch": batch,
        "week_end": batch.day + timedelta(days=6),
        "shown": shown,
        "forecasts": forecasts,
        "sources": [source for name in sorted(credits) if (source := source_named(name))],
        "silent": [w for w in woredas if w.pk not in has_message]
        if batch.kind == Batch.Kind.WEEKLY
        else [],
        "problem": in_short([p for message in shown for p in message.blockers()]),
        **_summary(request, batch),
    }


def _summary(request, batch: Batch) -> dict:
    mine = batch.messages.filter(woreda__in=request.officer.woredas())
    counts = {status: mine.filter(status=status).count() for status in Message.Status.values}
    return {"batch": batch, "counts": counts, "total": sum(counts.values())}


@officer_page
def home(request):
    """This week's messages, with anything urgent above them."""
    batches = Batch.objects.filter(zone__in=request.officer.zones()).select_related("zone")
    recent = batches.filter(day__gte=today() - timedelta(days=7), day__lte=today())
    alerts = recent.exclude(kind=Batch.Kind.WEEKLY).exclude(status=Batch.Status.SENT)
    alerts = alerts.filter(messages__woreda__in=request.officer.woredas()).distinct()
    weekly = recent.filter(kind=Batch.Kind.WEEKLY).first()
    sheets = [_sheet(request, batch) for batch in [*alerts, *([weekly] if weekly else [])]]
    return render(request, "dashboard/home.html", {"sheets": sheets, "weekly": weekly})


def _batch(request, pk: int) -> Batch:
    allowed = Batch.objects.filter(zone__in=request.officer.zones()).select_related("zone")
    return get_object_or_404(allowed, pk=pk)


@officer_page
def batch(request, pk: int):
    return render(request, "dashboard/batch.html", {"sheet": _sheet(request, _batch(request, pk))})


@officer_page
def history(request):
    batches = Batch.objects.filter(
        zone__in=request.officer.zones(), messages__woreda__in=request.officer.woredas()
    ).distinct()
    page = Paginator(batches.select_related("zone", "sent_by"), 30).get_page(
        request.GET.get("page")
    )
    return render(request, "dashboard/history.html", {"page": page})


# --- Deciding on a message -------------------------------------------------------------


def _message(request, pk: int) -> Message:
    """A message in one of this officer's woredas. Anything else doesn't exist for them."""
    mine = Message.objects.filter(woreda__in=request.officer.woredas())
    return get_object_or_404(mine.select_related("batch__zone", "woreda"), pk=pk)


def _answer(request, message: Message, problem: str = ""):
    """The changed row for HTMX, or the whole page again without it."""
    if not request.headers.get("HX-Request"):
        if problem:
            notices.error(request, problem)
        page = "/" if request.POST.get("back") == "home" else f"/batches/{message.batch_id}/"
        return redirect(f"{page}#m{message.pk}")
    message = _message(request, message.pk)
    context = _summary(request, message.batch) | {
        "message": message,
        "forecasts": _forecasts(message.batch, [message.woreda]),
        "problem": problem,
        "changed": True,
        "back": request.POST.get("back", ""),
    }
    return render(request, "dashboard/_message.html", context)


def _try(request, pk: int, step, *args):
    message = _message(request, pk)
    try:
        step(message, request.user, *args)
    except workflow.NotAllowed as problem:
        return _answer(request, message, str(problem))
    return _answer(request, message)


@require_POST
@officer_page
def approve(request, pk: int):
    return _try(request, pk, workflow.approve)


@require_POST
@officer_page
def reopen(request, pk: int):
    return _try(request, pk, workflow.reopen)


@require_POST
@officer_page
def reject(request, pk: int):
    form = RejectForm(request.POST)
    return _try(request, pk, workflow.reject, form.data.get("reason", ""))


@require_POST
@officer_page
def approve_waiting(request, pk: int):
    chosen = _batch(request, pk)
    try:
        count = workflow.approve_waiting(chosen, request.user, request.officer.woredas())
        notices.success(request, f"Approved {count} messages.")
    except workflow.NotAllowed as problem:
        notices.error(request, str(problem))
    return redirect("batch", pk=pk)


@officer_page
def edit(request, pk: int):
    message = _message(request, pk)
    bodies = {body.language: body for body in message.bodies.all()}
    form = WordsForm(
        request.POST or None, initial={code: body.text for code, body in bodies.items()}
    )
    if request.method == "POST" and form.is_valid():
        try:
            workflow.edit(message, request.user, form.cleaned_data)
        except workflow.NotAllowed as problem:
            form.add_error(None, str(problem))
        else:
            notices.success(request, f"Saved the message for {message.woreda}. Approve it next.")
            return redirect(f"/batches/{message.batch_id}/#m{message.pk}")
    boxes = [
        {
            "field": form[code],
            "size": describe(form[code].value() or "", code),
            "original": body.original if body.was_edited else "",
        }
        for code, body in bodies.items()
    ]
    context = {
        "message": message,
        "form": form,
        "boxes": boxes,
        "forecasts": _forecasts(message.batch, [message.woreda]),
    }
    return render(request, "dashboard/edit.html", context)


@require_POST
@officer_page
def length(request, language: str):
    """How long the words in a box are, while the officer types."""
    if language not in LANGUAGES:
        raise Http404
    words = request.POST.get(language, "")
    words = plain(words) if language == "om" else " ".join(words.split())
    problems = too_long(words, language)
    context = {"size": describe(words, language), "too_long": problems}
    return render(request, "dashboard/_length.html", context)


# --- Sending ---------------------------------------------------------------------------


@officer_page(senders_only=True)
def send(request, pk: int):
    """Shows what sending would do. Sends only after the box is ticked."""
    chosen = _batch(request, pk)
    if request.method == "POST":
        if request.POST.get("sure") != "yes":
            notices.error(request, "Tick the box to confirm, then press Send.")
            return redirect("send", pk=pk)
        try:
            done = sending.send(chosen, request.user)
        except workflow.NotAllowed as problem:
            notices.error(request, str(problem))
            return redirect("send", pk=pk)
        notices.success(
            request, f"Sent {len(done.rows)} messages to {done.farmers} farmers ({done.sms} SMS)."
        )
        return redirect("batch", pk=pk)
    context = {
        "batch": chosen,
        "plan": sending.plan(chosen),
        "languages": LANGUAGES,
        "waiting": chosen.messages.filter(status=Message.Status.WAITING).count(),
        "rejected": chosen.messages.filter(status=Message.Status.REJECTED).count(),
        "real": get_gateway().is_real,
        "progress": sending.progress(chosen) if chosen.is_sent else [],
    }
    return render(request, "dashboard/send.html", context)


@officer_page
def add_warning(request):
    form = WarningForm(request.POST or None, officer=request.officer)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        woredas = list(data["woredas"].select_related("zone"))
        made = workflow.add_official_warning(
            request.user,
            woredas[0].zone,
            woredas,
            data["topic"],
            data["source"],
            data["reference"],
            data["start"],
            data["end"],
            {language: data[language] for language in LANGUAGES},
        )
        notices.success(request, "Added the warning. Approve it, then it can be sent.")
        return redirect("batch", pk=made.pk)
    boxes = [
        {"field": form[code], "size": describe(form[code].value() or "", code)}
        for code in LANGUAGES
    ]
    return render(request, "dashboard/warning.html", {"form": form, "boxes": boxes})


@officer_page(senders_only=True)
def scripts(request, pk: int):
    """Texts to read out on the radio or record for calls, from the approved messages."""
    chosen = _batch(request, pk)
    approved = [
        message
        for message in chosen.messages.filter(status=Message.Status.APPROVED)
        .exclude(product=Message.OFFICIAL)
        .select_related("woreda")
    ]
    advisories = {
        message.woreda: Advisory(
            message.product,
            message.start,
            message.end,
            message.confidence,
            message.action,
            message.evidence,
        )
        for message in approved
    }
    official = bool(approved) and all(message.is_official for message in approved)
    parts = [
        {
            "name": name,
            "code": code,
            "radio": radio_script(chosen.zone, advisories, code, chosen.day, official),
            "calls": [
                (woreda, render_message(advisory, woreda, code, VOICE, chosen.day, official).text)
                for woreda, advisory in advisories.items()
            ],
        }
        for code, name in LANGUAGES.items()
        if advisories
    ]
    return render(request, "dashboard/scripts.html", {"batch": chosen, "parts": parts})


# --- Weather ---------------------------------------------------------------------------

RAIN_CLASSES = {
    "much below normal": "r1",
    "below normal": "r2",
    "normal": "r3",
    "above normal": "r4",
    "dry season": "r0",
    "not enough data": "r0",
}


@officer_page
def weather(request):
    woredas = list(request.officer.woredas())
    summaries = [summarise(woreda, today()) for woreda in woredas]
    shapes = [
        Shape(
            s.woreda.boundary,
            f"{s.woreda}: {s.rain_class}" + (f", {s.percent}% of normal" if s.percent else ""),
            RAIN_CLASSES[s.rain_class],
        )
        for s in summaries
    ]
    names = {day.source for s in summaries for day in s.forecast[:1]}
    context = {
        "summaries": summaries,
        "map": draw(shapes, width=420, label="Rain in the last 30 days compared with normal"),
        "legend": [(name, css) for name, css in RAIN_CLASSES.items() if css != "r0"],
        "sources": [source for name in sorted(names) if (source := source_named(name))],
        "made_up_map": any(woreda.is_sample for woreda in woredas),
        "day": today(),
    }
    return render(request, "dashboard/weather.html", context)


# --- Reach -----------------------------------------------------------------------------

WEEKS = 12


def _reach(request) -> dict:
    """Numbers for the officer's woredas over the last weeks, small groups hidden."""
    woredas = list(request.officer.woredas())
    mondays = reach.weeks_until(today(), WEEKS)
    weeks = reach.count_weeks(woredas, mondays)
    totals = {day: reach.total(week) for day, week in weeks.items()}
    # From the first to the newest week with messages. A week that isn't sent yet would
    # look as if everything had stopped.
    sent = [day for day in mondays if totals[day]["all"].sent] or mondays[-1:]
    mondays, chosen = [day for day in mondays if sent[0] <= day <= sent[-1]], sent[-1]
    group = request.GET.get("group") if request.GET.get("group") in reach.GROUPS else "all"
    top = max(totals[day]["all"].delivered for day in mondays)
    return {
        "week": chosen,
        "week_end": chosen + timedelta(days=6),
        "group": group,
        "groups": reach.GROUPS,
        "rows": [(w, weeks[chosen][w.pk][group].hidden()) for w in woredas],
        "together": totals[chosen][group].hidden(),
        "by_group": {name: totals[chosen][name].hidden() for name in reach.GROUPS},
        "trend": [
            (day, {name: totals[day][name].hidden() for name in reach.GROUPS})
            for day in reversed(mondays)
        ],
        "charts": [
            week_bars(label, [(d, reach.hide(totals[d][name].delivered)) for d in mondays], top)
            for name, label in reach.GROUPS.items()
        ],
        "smallest": reach.SMALLEST_GROUP,
        "woreda_count": len(woredas),
        "alerts": Batch.objects.filter(
            zone__in=request.officer.zones(), status=Batch.Status.SENT, day__gte=mondays[0]
        )
        .exclude(kind=Batch.Kind.WEEKLY)
        .count(),
    }


@officer_page
def reach_page(request):
    return render(request, "dashboard/reach.html", _reach(request))


@officer_page
def reach_summary(request):
    """One page to print for officials."""
    context = _reach(request)
    woredas = request.officer.woredas()
    since = context["trend"][-1][0]
    context |= {
        "reports": FieldReport.objects.filter(
            woreda__in=woredas, created_at__date__gte=since
        ).count(),
        "agents": Agent.objects.filter(
            woreda__in=woredas, is_active=True, telegram_id__isnull=False
        ).count(),
        "weeks": WEEKS,
        "day": today(),
    }
    return render(request, "dashboard/reach_summary.html", context)


@officer_page
def reach_export(request):
    woredas = list(request.officer.woredas())
    mondays = reach.weeks_until(today(), WEEKS)
    response = HttpResponse("\ufeff", content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="reach.csv"'
    sheet = csv.writer(response)
    steps = [field.name for field in fields(reach.Numbers)]
    sheet.writerow(["week from", "woreda", "group", *steps])
    for day, week in reach.count_weeks(woredas, mondays).items():
        for woreda in woredas:
            for group, label in reach.GROUPS.items():
                shown = week[woreda.pk][group].hidden()
                numbers = ["under 5" if shown[step] is None else shown[step] for step in steps]
                sheet.writerow([day, woreda, label, *numbers])
    return response


# --- Log -------------------------------------------------------------------------------


@officer_page(senders_only=True)
def log(request):
    entries = Entry.objects.all()
    if words := request.GET.get("q", "").strip():
        entries = entries.filter(summary__icontains=words) | entries.filter(who__icontains=words)
    page = Paginator(entries, 50).get_page(request.GET.get("page"))
    return render(request, "dashboard/log.html", {"page": page, "q": words})
