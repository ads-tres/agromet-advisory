"""The officers' work: who may do what, every step of a message, sending, and the log."""

import gzip
import re
from datetime import date, timedelta
from pathlib import Path

import pytest
from django.contrib.staticfiles import finders
from django.db import DatabaseError, IntegrityError, connection, transaction
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from advisories import sending, workflow
from advisories.batches import make_alert, make_weekly
from advisories.models import Batch, Message, MessageText
from advisories.tasks import make_alerts, make_weekly_messages
from audit.models import Entry, LogIsPermanent, record
from climate.models import DataRun, ForecastDay
from dashboard.models import LoginFailure, Officer
from geo.models import Woreda

TODAY = date(2026, 6, 22)
HTMX = {"HTTP_HX_REQUEST": "true"}


@pytest.fixture
def weekly(demo) -> Batch:
    return make_weekly(demo, TODAY)


@pytest.fixture
def browser(officers):
    """Signed-in clients, by officer."""

    def sign_in(name: str) -> Client:
        client = Client()
        client.force_login(getattr(officers, name))
        return client

    return sign_in


def message_for(batch: Batch, woreda: str) -> Message:
    return batch.messages.get(woreda__name_en=woreda)


def approve_all(batch: Batch, user) -> None:
    workflow.approve_waiting(batch, user, Woreda.objects.for_farmers())
    batch.refresh_from_db()


# --- Making messages -------------------------------------------------------------------


def test_monday_makes_one_message_per_woreda_in_both_languages(weekly):
    assert weekly.status == Batch.Status.DRAFT
    assert weekly.messages.count() == 10
    for message in weekly.messages.all():
        assert {body.language for body in message.bodies.all()} == {"am", "om"}
        assert message.reason
        assert message.is_official is False
        assert message.product != "heavy_rain"  # that's a separate alert


def test_making_again_changes_nothing_but_fills_gaps(weekly, demo):
    texts = {body.pk: body.text for m in weekly.messages.all() for body in m.bodies.all()}
    message_for(weekly, "Lume").delete()
    assert make_weekly(demo, TODAY) == weekly
    assert weekly.messages.count() == 10
    kept = {body.pk: body.text for m in weekly.messages.all() for body in m.bodies.all()}
    assert len(texts.items() & kept.items()) == 18


def test_a_week_has_one_set_of_messages(weekly, demo, officers, settings):
    """Running it again later in the week fills gaps, and never tells a farmer twice."""
    settings.DEMO_MODE = True
    wednesday, next_monday = TODAY + timedelta(days=2), TODAY + timedelta(days=7)
    message_for(weekly, "Lume").delete()
    assert make_weekly(demo, wednesday) == weekly
    assert weekly.messages.count() == 10

    approve_all(weekly, officers.zone)
    sending.send(weekly, officers.zone)
    message_for(weekly, "Lume").delete()
    assert make_weekly(demo, wednesday) == weekly
    assert weekly.messages.count() == 9  # too late for this week: it was already sent

    ForecastDay.objects.filter(issued_on=TODAY).update(issued_on=next_monday)
    assert make_weekly(demo, next_monday) not in (None, weekly)


def test_heavy_rain_makes_an_alert_once(demo, settings):
    alert = make_alert(demo, TODAY)
    names = [m.woreda.name_en for m in alert.messages.all()]
    assert names == ["Adami Tulu Jido Kombolcha", "Gimbichu"]
    # The next morning still shows the same Wednesday, so there's no second alert.
    tomorrow = TODAY + timedelta(days=1)
    ForecastDay.objects.filter(issued_on=TODAY).update(issued_on=tomorrow)
    assert make_alert(demo, tomorrow) is None
    # After a rejection it may be announced again.
    for message in alert.messages.all():
        Message.objects.filter(pk=message.pk).update(status=Message.Status.REJECTED)
    assert make_alert(demo, tomorrow).messages.count() == 2


def test_the_scheduled_jobs_make_messages_and_leave_a_record(demo):
    assert (make_weekly_messages(), make_alerts()) == (10, 2)
    assert set(DataRun.objects.values_list("job", flat=True)) >= {
        "Weekly messages",
        "Urgent alerts",
    }


def test_without_a_forecast_there_are_no_messages(demo, browser):
    ForecastDay.objects.all().delete()
    assert make_weekly(demo, TODAY) is None
    page = browser("zone").get("/").content.decode()
    assert "No messages for this week yet" in page


def test_a_woreda_without_a_forecast_is_named(demo, browser):
    Woreda.objects.get(name_en="Lume").forecast_days.all().delete()
    make_weekly(demo, TODAY)
    page = browser("zone").get("/").content.decode()
    assert "No message for Lume" in page


# --- Who may do what -------------------------------------------------------------------

PAGES = ["/", "/weather/", "/batches/", "/warnings/new/", "/log/"]


@pytest.mark.parametrize("page", PAGES)
def test_strangers_are_sent_to_the_login_page(client, db, page):
    response = client.get(page)
    assert response.status_code == 302
    assert response.url.startswith("/login/")


@pytest.mark.parametrize("page", PAGES)
def test_an_account_without_a_role_sees_nothing(client, demo, django_user_model, page):
    client.force_login(django_user_model.objects.create_user("nobody", password="x"))
    response = client.get(page)
    assert response.status_code == 403
    assert b"Ask an administrator" in response.content


def test_a_superuser_counts_as_an_administrator(admin_client, weekly):
    assert admin_client.get("/log/").status_code == 200
    assert admin_client.get(f"/batches/{weekly.pk}/").content.count(b'<li class="message') == 10


def test_a_woreda_officer_sees_and_decides_only_on_their_own_woreda(weekly, browser):
    client = browser("boset")
    page = client.get("/").content.decode()
    assert page.count('<li class="message') == 1
    assert "Boset" in page
    assert "Gimbichu" not in page

    other = message_for(weekly, "Lume")
    for step in ("approve", "reject", "reopen", "edit"):
        response = client.post(f"/messages/{other.pk}/{step}/", {"reason": "x"})
        assert response.status_code == 404, step
    other.refresh_from_db()
    assert other.status == Message.Status.WAITING

    assert client.post(f"/messages/{message_for(weekly, 'Boset').pk}/approve/").status_code == 302
    client.post(f"/batches/{weekly.pk}/approve/")
    assert weekly.messages.filter(status=Message.Status.APPROVED).count() == 1


def test_a_woreda_officer_cannot_send_or_read_the_log(weekly, browser, officers):
    approve_all(weekly, officers.zone)
    client = browser("boset")
    assert client.get(f"/batches/{weekly.pk}/send/").status_code == 403
    assert client.post(f"/batches/{weekly.pk}/send/", {"sure": "yes"}).status_code == 403
    assert client.get("/log/").status_code == 403
    assert client.get(f"/batches/{weekly.pk}/scripts/").status_code == 403
    weekly.refresh_from_db()
    assert not weekly.is_sent


def test_a_zone_officer_cannot_open_another_zone(weekly, officers, browser):
    from geo.models import Zone

    other = Zone.objects.create(name_en="Other", code="X", region=weekly.zone.region)
    Officer.objects.filter(user=officers.zone).update(zone=other)
    assert browser("zone").get(f"/batches/{weekly.pk}/").status_code == 404


def test_the_place_must_fit_the_role(sample_zone, django_user_model):
    user = django_user_model.objects.create_user("x", password="x")
    with pytest.raises(IntegrityError), transaction.atomic():
        Officer.objects.create(user=user, role="woreda", zone=sample_zone)


# --- Deciding on a message -------------------------------------------------------------


def test_a_message_goes_from_draft_to_sent(weekly, officers, settings):
    settings.DEMO_MODE = True
    first, second = weekly.messages.all()[:2]
    workflow.approve(first, officers.zone)
    weekly.refresh_from_db()
    assert weekly.status == Batch.Status.IN_REVIEW

    workflow.reject(second, officers.zone, "Not true here")
    approve_all(weekly, officers.zone)
    assert weekly.status == Batch.Status.APPROVED

    sending.send(weekly, officers.zone)
    weekly.refresh_from_db()
    assert (weekly.status, weekly.sent_by) == (Batch.Status.SENT, officers.zone)

    for step in (workflow.approve, workflow.reopen):
        with pytest.raises(workflow.NotAllowed, match="already sent"):
            step(first, officers.zone)
    with pytest.raises(workflow.NotAllowed, match="already sent"):
        sending.send(weekly, officers.zone)


def test_editing_keeps_the_original_and_needs_a_new_approval(weekly, officers):
    message = workflow.approve(message_for(weekly, "Boset"), officers.boset)
    original = message.bodies.get(language="om").text
    workflow.edit(message, officers.zone, {"om": "Boosat: ganamaan  haamaa’a"})
    body = message.bodies.get(language="om")
    assert body.text == "Boosat: ganamaan haamaa'a"  # tidied, with a straight apostrophe
    assert (body.original, body.edited_by) == (original, officers.zone)
    message.refresh_from_db()
    assert (message.status, message.decided_by) == (Message.Status.WAITING, None)
    entry = Entry.objects.get(action="message.edited")
    assert entry.data["changes"]["om"] == {"before": original, "after": body.text}


def test_saving_without_a_change_does_nothing(weekly, officers):
    message = workflow.approve(message_for(weekly, "Boset"), officers.boset)
    workflow.edit(message, officers.zone, {b.language: b.text for b in message.bodies.all()})
    message.refresh_from_db()
    assert message.status == Message.Status.APPROVED


@pytest.mark.parametrize(
    ("words", "problem"),
    [("", "can't be empty"), ("a" * 161, "Too long"), ("  ", "can't be empty")],
)
def test_words_that_cannot_be_sent_are_refused(weekly, officers, words, problem):
    with pytest.raises(workflow.NotAllowed, match=problem):
        workflow.edit(message_for(weekly, "Boset"), officers.zone, {"om": words})


def test_rejecting_needs_a_reason(weekly, officers):
    with pytest.raises(workflow.NotAllowed, match="Say why"):
        workflow.reject(message_for(weekly, "Boset"), officers.zone, "  ")


def test_nothing_is_sent_while_a_message_waits(weekly, officers, settings):
    settings.DEMO_MODE = True
    workflow.approve(message_for(weekly, "Boset"), officers.zone)
    with pytest.raises(workflow.NotAllowed, match="must be approved or rejected"):
        sending.send(weekly, officers.zone)


def test_unchecked_words_are_refused_outside_demo_mode(weekly, officers, settings):
    approve_all(weekly, officers.zone)
    with pytest.raises(workflow.NotAllowed, match="haven't been checked by a speaker"):
        sending.send(weekly, officers.zone)
    MessageText.objects.update(status="reviewed", reviewed_by="A", reviewed_on=TODAY)
    with pytest.raises(workflow.NotAllowed, match="hasn't been approved by the agriculture"):
        sending.send(weekly, officers.zone)
    MessageText.objects.update(approved_by="Zone office")
    sending.send(weekly, officers.zone)
    weekly.refresh_from_db()
    assert weekly.is_sent


# --- The pages, with and without JavaScript --------------------------------------------


def test_a_week_can_be_checked_and_sent_without_javascript(weekly, browser, settings):
    settings.DEMO_MODE = True
    client = browser("zone")
    boset = message_for(weekly, "Boset")
    edited = {"am": "ቦሰት፦ ውሃን በቁጠባ ይጠቀሙ።", "om": "Boosat: Bishaan qusadhaa."}
    response = client.post(f"/messages/{boset.pk}/edit/", edited)
    assert response.url == f"/batches/{weekly.pk}/#m{boset.pk}"

    response = client.post(f"/messages/{boset.pk}/approve/", {"back": "home"})
    assert response.url == f"/#m{boset.pk}"
    client.post(f"/messages/{message_for(weekly, 'Lume').pk}/reject/", {"reason": "Wrong day"})
    page = client.get(f"/batches/{weekly.pk}/").content.decode()
    assert "8 waiting, 1 approved, 1 rejected" in page
    assert "Boosat: Bishaan qusadhaa." in page
    assert "Wrong day" in page

    client.post(f"/batches/{weekly.pk}/approve/")
    page = client.get(f"/batches/{weekly.pk}/send/").content.decode()
    assert "Send 9 messages to 0 farmers" in page
    assert "1 rejected message won't be sent." in page

    client.post(f"/batches/{weekly.pk}/send/")  # the box isn't ticked
    weekly.refresh_from_db()
    assert not weekly.is_sent
    response = client.post(f"/batches/{weekly.pk}/send/", {"sure": "yes"}, follow=True)
    assert "Sent 9 messages" in response.content.decode()
    weekly.refresh_from_db()
    assert weekly.is_sent
    page = client.get(f"/batches/{weekly.pk}/send/").content.decode()
    assert "1 rejected message wasn&#x27;t sent." in page


def test_htmx_gets_only_the_row_and_the_new_numbers(weekly, browser):
    client = browser("zone")
    message = message_for(weekly, "Boset")
    page = client.post(f"/messages/{message.pk}/approve/", **HTMX).content.decode()
    assert "<html" not in page
    assert page.count("<li ") == 1
    assert "9 waiting, 1 approved, 0 rejected" in page
    assert 'hx-swap-oob="true"' in page
    page = client.post(f"/messages/{message.pk}/reject/", {"reason": ""}, **HTMX).content.decode()
    assert "Say why the message is rejected." in page


def test_a_mistake_on_the_edit_page_keeps_what_was_typed(weekly, browser):
    message = message_for(weekly, "Boset")
    words = {"am": "ቦሰት", "om": "b" * 170}
    page = browser("zone").post(f"/messages/{message.pk}/edit/", words).content.decode()
    assert "Too long: 170 of 160 characters, 2 SMS." in page
    assert "b" * 170 in page
    message.refresh_from_db()
    assert not message.bodies.get(language="om").was_edited


def test_the_length_is_counted_while_typing(weekly, browser):
    client = browser("zone")
    assert client.post("/length/om/", {"om": "abc"}).content == b"3 of 160 characters, 1 SMS"
    assert b"Too long" in client.post("/length/am/", {"am": "ሀ" * 135}).content
    assert client.post("/length/fr/", {"fr": "x"}).status_code == 404


def test_words_typed_by_an_officer_are_shown_as_text(weekly, officers, browser):
    workflow.edit(message_for(weekly, "Boset"), officers.zone, {"om": "<script>x</script>"})
    page = browser("zone").get("/").content.decode()
    assert "<script>x" not in page
    assert "&lt;script&gt;x" in page


def test_radio_and_call_scripts_use_only_approved_messages(weekly, officers, browser):
    workflow.approve(message_for(weekly, "Boset"), officers.zone)
    page = browser("zone").get(f"/batches/{weekly.pk}/scripts/").content.decode()
    assert "Boosat" in page
    assert "Lumee" not in page
    assert "Kun yaalii dha" in page  # only a test, because the weather is made up


def test_weather_page_compares_with_normal(demo, browser):
    page = browser("zone").get("/weather/").content.decode()
    assert "Much below normal, 29%" in page
    assert "These shapes are made up" in page
    assert "Not a real forecast" in page


# --- Official warnings -----------------------------------------------------------------

WARNING = {
    "topic": "pest",
    "source": "Oromia Bureau of Agriculture",
    "reference": "Letter 12/2018",
    "start": "2026-06-22",
    "end": "2026-06-29",
    "am": "ቦሰት፦ የግብርና ቢሮ ማስጠንቀቂያ።",
    "om": "Boosat: akeekkachiisa biiroo qonnaa.",
}


def test_an_official_warning_is_passed_on_word_for_word(demo, browser, officers, settings):
    woredas = [w.pk for w in Woreda.objects.for_farmers()[:2]]
    response = browser("zone").post("/warnings/new/", WARNING | {"woredas": woredas}, follow=True)
    page = response.content.decode()
    assert "Official warning: pest or crop disease" in page
    assert "Letter 12/2018" in page
    batch = Batch.objects.get(kind="official")
    assert batch.messages.count() == 2
    # The officer wrote the words, so nothing waits for a translator, only for approval.
    approve_all(batch, officers.zone)
    sending.send(batch, officers.zone)
    assert Batch.objects.get(kind="official").is_sent


@pytest.mark.parametrize("missing", ["source", "reference", "woredas", "om"])
def test_a_warning_needs_its_source(demo, browser, missing):
    data = WARNING | {"woredas": [Woreda.objects.for_farmers().first().pk]}
    del data[missing]
    page = browser("zone").post("/warnings/new/", data)
    assert page.status_code == 200
    assert not Batch.objects.exists()


def test_the_database_also_refuses_a_warning_without_a_source(demo):
    with pytest.raises(IntegrityError), transaction.atomic():
        Batch.objects.create(zone=demo, kind="official", day=TODAY, topic="hail")


def test_a_woreda_officer_can_warn_only_their_own_woreda(demo, browser):
    other = Woreda.objects.get(name_en="Lume")
    page = browser("boset").post("/warnings/new/", WARNING | {"woredas": [other.pk]})
    assert page.status_code == 200
    assert not Batch.objects.exists()


# --- The log ---------------------------------------------------------------------------


def test_every_step_is_logged_with_the_person(weekly, officers, settings, browser):
    settings.DEMO_MODE = True
    message = workflow.approve(message_for(weekly, "Boset"), officers.boset)
    workflow.reopen(message, officers.zone)
    workflow.reject(message, officers.zone, "Wrong day")
    approve_all(weekly, officers.zone)
    sending.send(weekly, officers.zone)
    log = [(entry.who, entry.action) for entry in Entry.objects.order_by("id")]
    assert log[:4] == [
        ("The system", "batch.made"),
        ("boset", "message.approved"),
        ("zone", "message.reopened"),
        ("zone", "message.rejected"),
    ]
    assert log[-1] == ("zone", "batch.sent")
    page = browser("zone").get("/log/", {"q": "Wrong day"}).content.decode()
    assert "Rejected Week ahead, Boset: Wrong day" in page
    assert "Took back" not in page


def test_the_log_cannot_be_changed_or_deleted(db, admin_client):
    entry = record(None, "test", "Something happened")
    entry.summary = "Nothing happened"
    for attempt in (
        entry.save,
        entry.delete,
        Entry.objects.all().delete,
        lambda: Entry.objects.update(summary="x"),
    ):
        with pytest.raises(LogIsPermanent):
            attempt()
    # Not even with plain SQL.
    for sql in ("UPDATE audit_entry SET summary = 'x'", "DELETE FROM audit_entry"):
        with pytest.raises(DatabaseError, match="can't be changed"), transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(sql)
    assert Entry.objects.get().summary == "Something happened"
    url = reverse("admin:audit_entry_change", args=[entry.pk])
    assert admin_client.get(url).status_code == 200
    assert admin_client.post(url, {"summary": "x"}).status_code == 403


# --- Signing in ------------------------------------------------------------------------


def try_login(client, name="zone", password="wrong"):
    return client.post("/login/", {"username": name, "password": password})


def test_signing_in_and_out(client, demo, officers):
    assert try_login(client, password="a-long-password").url == "/"
    assert client.get("/").status_code == 200
    client.post("/logout/")
    assert client.get("/").status_code == 302


def test_password_guessing_is_slowed_down(client, demo, officers):
    for _ in range(5):
        assert b"Check both and try again" in try_login(client).content
    # Now even the right password has to wait, on the dashboard and in the admin.
    page = try_login(client, password="a-long-password")
    assert b"Wait 5 minutes" in page.content
    right = {"username": "zone", "password": "a-long-password"}
    assert client.post("/admin/login/", right).status_code == 200
    # Trying during the wait doesn't make it longer.
    assert LoginFailure.objects.count() == 5
    assert try_login(client, "admin", "a-long-password").status_code == 302

    LoginFailure.objects.update(at=timezone.now() - timedelta(minutes=6))
    assert try_login(Client(), password="a-long-password").status_code == 302
    assert not LoginFailure.objects.filter(username="zone").exists()


# --- Weight ----------------------------------------------------------------------------


def weight(html: str) -> int:
    """Bytes for a first visit, before compression: the page, its styles and scripts."""
    files = set(re.findall(r'(?:href|src)="/static/([^"]+)"', html))
    assert "http" not in " ".join(re.findall(r'(?:src|<link[^>]*href)="([^"]+)"', html))
    return len(html.encode()) + sum(Path(finders.find(name)).stat().st_size for name in files)


def test_every_page_is_under_100_kb(demo, browser, officers, settings):
    settings.DEMO_MODE = True
    weekly, alert = make_weekly(demo, TODAY), make_alert(demo, TODAY)
    client = browser("zone")
    approve_all(alert, officers.zone)
    pages = [*PAGES, f"/batches/{weekly.pk}/", f"/batches/{alert.pk}/send/"]
    pages += [f"/batches/{alert.pk}/scripts/", f"/messages/{weekly.messages.first().pk}/edit/"]
    for page in pages:
        html = client.get(page).content.decode()
        assert weight(html) < 100_000, f"{page} weighs {weight(html)}"
    # What a phone really downloads for the heaviest page.
    assert len(gzip.compress(client.get("/").content)) < 15_000
