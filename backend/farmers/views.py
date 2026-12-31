"""Pages to register farmers and look after their data. Numbers are always shown masked."""

from django.contrib import messages as notices
from django.core.paginator import Paginator
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from django.views.decorators.http import require_POST

from advisories.languages import LANGUAGES
from dashboard.access import officer_page

from . import services
from .forms import ImportForm, RegistrationForm
from .importing import COLUMNS, BadFile, import_farmers
from .models import Consent, Farmer, Household
from .phones import InvalidPhone, normalise


def _mine(request):
    farmers = Farmer.objects.in_woredas(request.officer.woredas())
    return farmers.select_related("household__kebele__woreda").prefetch_related("consents")


@sensitive_post_parameters("q")
@sensitive_variables()
@officer_page
def farmer_list(request):
    """The search is a POST, so that a number never ends up in an address or an access log."""
    farmers, words = _mine(request), request.POST.get("q", "").strip()
    if words:
        try:
            farmers = farmers.with_phone(normalise(words))
        except InvalidPhone:
            farmers = farmers.filter(name__icontains=words)
    active = Farmer.objects.in_woredas(request.officer.woredas()).reachable()
    context = {
        "page": Paginator(farmers, 50).get_page(request.GET.get("page")),
        "searched": bool(words),
        "counts": {
            "all": active.count(),
            "women": active.filter(gender=Farmer.Gender.WOMAN).count(),
            "youth": active.filter(is_youth=True).count(),
        },
    }
    return render(request, "farmers/list.html", context)


@sensitive_post_parameters("phone", "name")
@sensitive_variables()
@officer_page
def register(request):
    household = None
    if number := request.POST.get("household") or request.GET.get("household"):
        mine = Household.objects.filter(kebele__woreda__in=request.officer.woredas())
        household = get_object_or_404(mine, pk=number if number.isdigit() else 0)
    form = RegistrationForm(request.POST or None, officer=request.officer, household=household)
    texts = [services.consent_text(language) for language in LANGUAGES]
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        new = services.NewFarmer(
            phone=data["phone"],
            language=data["language"],
            woreda=household.kebele.woreda if household else data["woreda"],
            kebele=household.kebele.name_en if household else data["kebele"],
            name=data["name"],
            gender=data["gender"],
            is_youth=data["youth"],
        )
        try:
            farmer = services.register(new, Consent.How.FORM, request.user, household)
        except services.NotRegistered as problem:
            form.add_error(None, str(problem))
        else:
            notices.success(request, "Registered. The farmer gets the next message.")
            return redirect("farmer", pk=farmer.pk)
    context = {"form": form, "texts": texts, "household": household}
    return render(request, "farmers/register.html", context)


def _farmer(request, pk: int) -> Farmer:
    return get_object_or_404(_mine(request), pk=pk)


@officer_page
def farmer(request, pk: int):
    found = _farmer(request, pk)
    others = found.household.farmers.exclude(pk=found.pk).prefetch_related("consents")
    context = {
        "farmer": found,
        "others": others,
        "has_room": len(others) + 1 < Household.MOST_PEOPLE,
        "consents": found.consents.select_related("text", "recorded_by"),
    }
    return render(request, "farmers/farmer.html", context)


@require_POST
@officer_page
def stop(request, pk: int):
    if services.stop(_farmer(request, pk), Consent.How.FORM, request.user):
        notices.success(request, "Stopped. This farmer gets no more messages.")
    return redirect("farmer", pk=pk)


@require_POST
@sensitive_variables()
@officer_page
def export(request, pk: int):
    response = JsonResponse(
        services.export(_farmer(request, pk), request.user),
        json_dumps_params={"ensure_ascii": False, "indent": 2},
    )
    response["Content-Disposition"] = f'attachment; filename="farmer-{pk}.json"'
    response["Cache-Control"] = "no-store"
    return response


@officer_page
def delete(request, pk: int):
    found = _farmer(request, pk)
    if request.method == "POST":
        services.delete(found, request.user)
        notices.success(request, "Deleted. Nothing about this farmer is kept.")
        return redirect("farmers")
    return render(request, "farmers/delete.html", {"farmer": found})


@sensitive_variables()
@officer_page
def import_list(request):
    form, report = ImportForm(request.POST or None, request.FILES or None), None
    if request.method == "POST" and form.is_valid():
        try:
            report = import_farmers(
                form.cleaned_data["file"].read(), request.officer.woredas(), request.user
            )
        except BadFile as problem:
            form.add_error("file", str(problem))
    return render(request, "farmers/import.html", {"form": form, "report": report})


@officer_page
def import_example(request):
    woreda = request.officer.woredas().first() or "Name of the woreda"
    # Not a real number, so that nobody is registered by adding the example itself.
    row = ["09XX XXXXXX", "Name of the farmer", "Oromo", str(woreda), "Name of the kebele"]
    lines = [",".join(COLUMNS), ",".join([*row, "woman", "yes", "yes"])]
    response = HttpResponse("\ufeff" + "\r\n".join(lines) + "\r\n", content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="farmers-example.csv"'
    return response
