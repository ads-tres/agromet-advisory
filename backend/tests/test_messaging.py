"""SMS: nobody gets two, nobody unlisted gets one, and what farmers answer."""

import logging
from datetime import date, timedelta
from decimal import Decimal
from io import StringIO

import httpx
import pytest
from django.core.management import CommandError, call_command
from django.test import Client
from django.utils import timezone

from advisories import sending, workflow
from advisories.batches import make_weekly
from advisories.models import MessageText
from farmers import services
from farmers.models import Consent, Farmer
from farmers.privacy import PhoneFilter
from farmers.services import NewFarmer
from geo.models import Woreda
from messaging import gateways, tasks
from messaging.delivery import deliver, queue
from messaging.gateways import AfroMessage, LogGateway, NotAllowed, Refused, TryLater, Unsure
from messaging.models import InboundMessage, OutboundMessage
from messaging.replies import receive
from telegram_bot.tasks import tell_agents

TODAY = date(2026, 6, 22)
NUMBERS = ["+251911000001", "+251911000002", "+251911000003"]
Status = OutboundMessage.Status


class FakeGateway(gateways.Gateway):
    """Remembers what it was asked to send. Counts as real, so every safety check applies."""

    name, is_real = "fake", True

    def __init__(self, problems=None):
        self.sent, self.problems = [], problems or {}

    def send(self, to, text, reference):
        if to in self.problems:
            raise self.problems[to]
        self.sent.append((to, text))
        return f"id-{len(self.sent)}"


@pytest.fixture
def farmers(sample_zone) -> list[Farmer]:
    call_command("load_consent_texts", stdout=StringIO())
    boset = Woreda.objects.get(name_en="Boset")
    return [
        services.register(NewFarmer(number, language, boset, "Dire"), Consent.How.FORM)
        for number, language in zip(NUMBERS, ["om", "am", "om"], strict=True)
    ]


@pytest.fixture
def checked(demo):
    """Every text checked by a speaker, and every action approved."""
    MessageText.objects.update(
        status="reviewed", reviewed_by="A", reviewed_on=TODAY, approved_by="Office"
    )


@pytest.fixture
def approved(demo, officers, checked):
    batch = make_weekly(demo, TODAY)
    workflow.approve_waiting(batch, officers.zone, Woreda.objects.for_farmers())
    batch.refresh_from_db()
    return batch


@pytest.fixture
def gateway(monkeypatch, settings) -> FakeGateway:
    fake, settings.SMS_PER_SECOND = FakeGateway(), 10_000
    monkeypatch.setattr(tasks, "get_gateway", lambda: fake)
    monkeypatch.setattr(sending, "get_gateway", lambda: fake)
    return fake


@pytest.fixture
def send(approved, officers, django_capture_on_commit_callbacks):
    def press():
        with django_capture_on_commit_callbacks(execute=True):
            sending.send(approved, officers.zone)
        return approved

    return press


# --- One message for each farmer -------------------------------------------------------


def test_every_farmer_gets_one_message_in_their_language(farmers, send, gateway):
    batch = send()
    assert sorted(to for to, _ in gateway.sent) == NUMBERS
    texts = dict(gateway.sent)
    boset = batch.messages.get(woreda__name_en="Boset")
    assert texts[NUMBERS[0]] == boset.bodies.get(language="om").text
    assert texts[NUMBERS[1]] == boset.bodies.get(language="am").text
    sms = OutboundMessage.objects.get(farmer=farmers[0])
    assert (sms.status, sms.gateway_id, sms.gateway) == ("sent", "id-1", "fake")
    assert sms.sent_at


def test_sending_a_batch_again_sends_nothing_twice(farmers, send, gateway):
    batch = send()
    for _ in range(3):
        assert tasks.send_batch(batch.pk) == 0
        assert queue(batch) == 0
    for sms in OutboundMessage.objects.all():
        assert deliver(sms.pk, gateway) == "sent"
    assert len(gateway.sent) == 3


def test_two_workers_cannot_send_the_same_message(farmers, approved):
    queue(approved)
    sms = OutboundMessage.objects.first()
    first = FakeGateway()

    class Slow(FakeGateway):
        def send(self, to, text, reference):
            # While this one is busy, another worker tries the same message.
            assert deliver(sms.pk, first) == Status.SENDING
            return super().send(to, text, reference)

    slow = Slow()
    assert deliver(sms.pk, slow) == "sent"
    assert (len(slow.sent), len(first.sent)) == (1, 0)


def test_one_failure_does_not_stop_the_rest(farmers, send, gateway):
    gateway.problems = {NUMBERS[0]: Refused("Wrong number"), NUMBERS[1]: Unsure("Broke off")}
    send()
    found = {sms.farmer: (sms.status, sms.note) for sms in OutboundMessage.objects.all()}
    assert found == {
        farmers[0]: ("failed", "Wrong number"),
        farmers[1]: ("unsure", "Broke off"),
        farmers[2]: ("sent", ""),
    }


def test_a_message_that_was_not_sent_waits_for_another_try(farmers, approved):
    queue(approved)
    sms = OutboundMessage.objects.get(farmer=farmers[0])
    with pytest.raises(TryLater):
        deliver(sms.pk, FakeGateway({NUMBERS[0]: TryLater("Busy")}))
    sms.refresh_from_db()
    assert sms.status == "queued"
    assert deliver(sms.pk, FakeGateway()) == "sent"


def test_stuck_messages_are_picked_up_but_not_a_day_later(farmers, send, gateway):
    gateway.problems = {number: Unsure("Broke off") for number in NUMBERS}
    send()
    gateway.problems = {}
    now = timezone.now()
    for farmer, status, hours in zip(
        farmers, ["queued", "queued", "unsure"], [1, 25, 1], strict=True
    ):
        farmer.outbound.update(status=status, created_at=now - timedelta(hours=hours))
    assert tasks.send_waiting() == 2
    assert [to for to, _ in gateway.sent] == [NUMBERS[0]]
    late = farmers[1].outbound.get()
    assert (late.status, late.note) == ("skipped", "Too late to be useful.")
    assert farmers[2].outbound.get().status == "unsure"  # it may have been sent


def test_when_the_company_cannot_be_reached_the_rest_waits(farmers, send, gateway):
    gateway.problems = {NUMBERS[1]: TryLater("No connection")}
    send()
    assert [to for to, _ in gateway.sent] == [NUMBERS[0]]
    assert OutboundMessage.objects.filter(status="queued").count() == 2
    gateway.problems = {}
    assert tasks.send_waiting() == 2
    assert sorted(to for to, _ in gateway.sent) == NUMBERS


def test_alerts_go_before_weekly_messages(farmers, approved, officers, gateway):
    boset = Woreda.objects.filter(name_en="Boset")
    words = {"om": "Akeekkachiisa", "am": "ማስጠንቀቂያ"}
    warning = workflow.add_official_warning(
        officers.zone, approved.zone, boset, "hail", "EMI", "No. 5", TODAY, TODAY, words
    )
    workflow.approve_waiting(warning, officers.zone, boset)
    for batch in (approved, warning):
        batch.status = "sent"
        batch.save()
        queue(batch)
    assert tasks.send_waiting() == 6
    texts = [text for _, text in gateway.sent]
    assert set(texts[:3]) == set(words.values())


def test_only_one_worker_sends_at_a_time(farmers, send, gateway, monkeypatch):
    from contextlib import nullcontext

    batch = send()
    OutboundMessage.objects.update(status="queued")
    monkeypatch.setattr(tasks, "only_one", lambda name: nullcontext(False))
    assert tasks.send_batch(batch.pk) == 0
    assert len(gateway.sent) == 3  # only the first time


def test_the_speed_limit_is_only_for_real_messages(farmers, send, gateway, monkeypatch, settings):
    settings.SMS_PER_SECOND = 0.1  # one every 10 seconds, minus the time that sending took
    pauses = []
    monkeypatch.setattr(tasks.time, "sleep", pauses.append)
    batch = send()
    assert len(pauses) == 3
    assert all(8 < pause < 10 for pause in pauses)
    pauses.clear()
    OutboundMessage.objects.update(status="queued")
    monkeypatch.setattr(tasks, "get_gateway", LogGateway)
    tasks.send_batch(batch.pk)
    assert pauses == [0] * 3


def test_a_real_message_does_not_wait_for_made_up_farmers(
    farmers, send, gateway, monkeypatch, settings
):
    """In a meeting, the official's phone should ring at once, not after 300 pauses."""
    call_command("seed_demo_farmers", stdout=StringIO())
    settings.SMS_PER_SECOND = 5
    pauses = []
    monkeypatch.setattr(tasks.time, "sleep", pauses.append)
    send()
    assert {to for to, _ in gateway.sent} == set(NUMBERS)
    assert OutboundMessage.objects.filter(status="skipped").count() == 300
    assert len(pauses) == 3


def test_a_batch_that_was_taken_back_is_no_error(db, settings):
    """After "setup_demo --start-over", jobs for the old batch may still be waiting."""
    settings.TELEGRAM_BOT_TOKEN = "123:made-up"
    for job in (tasks.send_batch, tasks.simulate_answers, tell_agents):
        assert job(987_654) == 0


def test_farmers_who_stop_get_nothing_more(farmers, approved, gateway):
    queue(approved)
    receive(NUMBERS[0], "Dhaabi")
    services.stop(farmers[1], Consent.How.FORM)  # stopped by an officer, after queueing
    for sms in OutboundMessage.objects.all():
        deliver(sms.pk, gateway)
    assert [to for to, _ in gateway.sent] == [NUMBERS[2]]
    skipped = OutboundMessage.objects.filter(status="skipped")
    assert {sms.note for sms in skipped} == {"The farmer stopped the messages."}


def test_deleting_a_farmer_keeps_only_an_anonymous_count(farmers, send, gateway):
    send()
    receive(NUMBERS[0], "Hello")
    services.delete(farmers[0], None)
    assert OutboundMessage.objects.count() == 3
    assert OutboundMessage.objects.filter(farmer=None, status="sent").count() == 1
    assert not InboundMessage.objects.exists()


# --- Real phones -----------------------------------------------------------------------


def test_made_up_farmers_never_get_a_real_message(sample_zone, approved, gateway):
    call_command("seed_demo_farmers", stdout=StringIO())
    queue(approved)
    for number in OutboundMessage.objects.values_list("pk", flat=True)[:20]:
        assert deliver(number, gateway) == "skipped"
    assert gateway.sent == []


def test_unchecked_words_never_reach_a_real_phone(farmers, demo, officers, gateway, settings):
    settings.DEMO_MODE = True
    batch = make_weekly(demo, TODAY)
    workflow.approve_waiting(batch, officers.zone, Woreda.objects.for_farmers())
    with pytest.raises(workflow.NotAllowed, match="haven't been checked by a speaker"):
        sending.send(batch, officers.zone)
    # Even if a message gets into the queue some other way, it's stopped at the end.
    queue(batch)
    for number in OutboundMessage.objects.values_list("pk", flat=True):
        assert deliver(number, gateway) == "skipped"
    assert gateway.sent == []


@pytest.fixture
def afro(settings):
    """AfroMessage with a stand-in for its server."""
    settings.SMS_BACKEND = "afromessage"
    settings.AFROMESSAGE_API_TOKEN = "token"
    settings.AFROMESSAGE_SENDER = "AgroMet"
    settings.AFROMESSAGE_IDENTIFIER = "short-code"
    settings.SMS_ALLOWED_NUMBERS = ["0911 000 001"]
    settings.PUBLIC_URL = "https://example.et/"
    settings.SMS_WEBHOOK_SECRET = "a-secret"
    asked = []

    def make(answer=None, status=200, error=None):
        def handler(request):
            asked.append(request)
            if error:
                raise error
            if answer is None:
                return httpx.Response(status, text="<html>")
            return httpx.Response(status, json=answer)

        return AfroMessage(httpx.Client(transport=httpx.MockTransport(handler)))

    make.asked = asked
    return make


GOOD = {"acknowledge": "success", "response": {"message_id": "abc", "status": "in progress"}}


def test_afromessage_gets_the_number_the_words_and_a_place_to_report(afro):
    import json

    assert afro(GOOD).send(NUMBERS[0], "Rooba", "ref-1") == "abc"
    [request] = afro.asked
    assert str(request.url) == "https://api.afromessage.com/api/send"
    assert request.headers["Authorization"] == "Bearer token"
    assert json.loads(request.content) == {
        "to": NUMBERS[0],
        "message": "Rooba",
        "from": "short-code",
        "sender": "AgroMet",
        "callback": "https://example.et/sms/delivery/a-secret/ref-1/",
    }


def test_an_unlisted_number_is_refused_before_anything_leaves(afro, settings):
    with pytest.raises(NotAllowed, match="SMS_ALLOWED_NUMBERS"):
        afro(GOOD).send(NUMBERS[1], "Rooba", "ref")
    settings.SMS_ALLOWED_NUMBERS = []
    with pytest.raises(NotAllowed):
        afro(GOOD).send(NUMBERS[0], "Rooba", "ref")
    settings.SMS_ALLOWED_NUMBERS = ["not a number", "0111234567"]
    with pytest.raises(NotAllowed):
        afro(GOOD).send(NUMBERS[0], "Rooba", "ref")
    assert afro.asked == []


@pytest.mark.parametrize(
    ("answer", "status", "error", "problem"),
    [
        ({"acknowledge": "error", "response": {"errors": ["Bad sender"]}}, 200, None, Refused),
        ({"acknowledge": "error", "response": "Bad token"}, 401, None, Refused),
        (GOOD, 429, None, TryLater),
        (GOOD, 503, None, Unsure),
        (None, 200, None, Unsure),
        (GOOD, 200, httpx.ConnectError("no route"), TryLater),
        (GOOD, 200, httpx.ReadTimeout("slow"), Unsure),
    ],
)
def test_afromessage_problems_are_told_apart(afro, answer, status, error, problem):
    with pytest.raises(problem):
        afro(answer, status, error).send(NUMBERS[0], "Rooba", "ref")


def test_an_error_from_the_company_never_repeats_the_number(afro):
    answer = {"acknowledge": "error", "response": {"errors": ["0911000001 is blocked"]}}
    with pytest.raises(Refused) as problem:
        afro(answer).send(NUMBERS[0], "Rooba", "ref")
    assert "[phone] is blocked" in str(problem.value)


def test_by_default_messages_only_go_to_the_log(farmers, send, caplog):
    with caplog.at_level("INFO", logger="agromet.sms"):
        send()
    assert isinstance(gateways.get_gateway(), LogGateway)
    assert sum("only written here" in line for line in caplog.messages) == 3
    assert "911000001" not in caplog.text
    assert set(OutboundMessage.objects.values_list("status", flat=True)) == {"sent"}


def test_a_wrong_backend_name_is_an_error(settings):
    settings.SMS_BACKEND = "carrier-pigeon"
    with pytest.raises(ValueError, match="Use log or afromessage"):
        gateways.get_gateway()


def test_the_test_command_respects_the_safety_switch(afro, monkeypatch):
    out = StringIO()
    monkeypatch.setitem(gateways.GATEWAYS, "afromessage", lambda: afro(GOOD))
    call_command("send_test_sms", "0911000001", stdout=out)
    assert "Sent. The company's id: abc" in out.getvalue()
    with pytest.raises(CommandError, match="SMS_ALLOWED_NUMBERS"):
        call_command("send_test_sms", "0922000001", stdout=out)


# --- Delivery reports ------------------------------------------------------------------


@pytest.fixture
def one_sms(farmers, send, gateway, settings) -> OutboundMessage:
    settings.SMS_WEBHOOK_SECRET = "a-secret"
    send()
    return OutboundMessage.objects.get(farmer=farmers[0])


@pytest.mark.parametrize(
    ("word", "status"),
    [
        ("DELIVERED", "delivered"),
        ("Delivrd", "delivered"),
        ("UNDELIV", "failed"),
        ("rejected", "failed"),
        ("Send is in progress", "sent"),
        ("", "sent"),
    ],
)
def test_delivery_reports_change_the_status(one_sms, word, status):
    address = f"/sms/delivery/a-secret/{one_sms.reference}/"
    assert Client().get(address, {"message_id": "x", "status": word}).status_code == 200
    one_sms.refresh_from_db()
    assert one_sms.status == status


def test_reports_also_arrive_as_json_and_a_late_failure_changes_nothing(one_sms):
    address = f"/sms/delivery/a-secret/{one_sms.reference}/"
    post = {"content_type": "application/json"}
    Client(enforce_csrf_checks=True).post(address, {"status": "DELIVRD"}, **post)
    Client().post(address, {"status": "FAILED"}, **post)
    Client().post(address, "not json", **post)
    one_sms.refresh_from_db()
    assert one_sms.status == "delivered"
    assert one_sms.delivered_at


def test_without_the_secret_the_addresses_do_not_exist(one_sms, settings):
    report = f"/sms/delivery/%s/{one_sms.reference}/"
    data = {"status": "DELIVRD", "from": NUMBERS[0], "message": "1"}
    assert Client().get(report % "guess", data).status_code == 404
    assert Client().post("/sms/incoming/guess/", data).status_code == 404
    settings.SMS_WEBHOOK_SECRET = ""
    assert Client().get(report % "a-secret", data).status_code == 404
    one_sms.refresh_from_db()
    assert one_sms.status == "sent"


def test_the_secret_stays_out_of_the_logs(settings):
    settings.SMS_WEBHOOK_SECRET = "a-secret"
    record = logging.LogRecord("x", 20, "", 0, "GET /sms/incoming/a-secret/", (), None)
    PhoneFilter().filter(record)
    assert record.getMessage() == "GET /sms/incoming/[secret]/"


# --- Replies ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "kind", "useful"),
    [
        ("1", "useful", True),
        (" 2. ", "not_useful", False),
        ("፩", "useful", True),
        ("Galatoomaa", "other", None),
        ("12", "other", None),
    ],
)
def test_answers_belong_to_the_last_message(one_sms, text, kind, useful):
    data = {"from": "0911000001", "message": text}
    assert Client().post("/sms/incoming/a-secret/", data).status_code == 200
    reply = InboundMessage.objects.get()
    assert (reply.kind, reply.about) == (kind, one_sms)
    one_sms.refresh_from_db()
    assert one_sms.useful is useful


def test_an_answer_long_after_a_message_is_not_about_it(one_sms):
    one_sms.sent_at = timezone.now() - timedelta(days=15)
    one_sms.save()
    reply = receive(NUMBERS[0], "1")
    assert (reply.kind, reply.about) == ("useful", None)


def test_stopping_by_sms(one_sms, farmers):
    Client().get("/sms/incoming/a-secret/", {"from": NUMBERS[0], "message": "STOP"})
    consent = farmers[0].consents.get()
    assert (consent.withdrawn_how, consent.withdrawn_at is not None) == ("sms", True)
    assert Farmer.objects.reachable().count() == 2


def test_a_reply_from_someone_unknown_is_kept_without_the_number(farmers):
    reply = receive("+251922000009", "Call me on 0922 000 009")
    assert (reply.farmer, reply.text) == (None, "Call me on [phone]")


def test_officers_read_other_replies_from_their_own_woreda(one_sms, officers):
    receive(NUMBERS[0], "Roobni hin dhufne")
    receive(NUMBERS[0], "1")
    client = Client()
    client.force_login(officers.boset)
    page = client.get("/replies/").content.decode()
    assert "Roobni hin dhufne" in page
    assert "Replies (1)" in page
    reply = InboundMessage.objects.get(kind="other")
    client.post(f"/replies/{reply.pk}/read/")
    reply.refresh_from_db()
    assert reply.read_by == officers.boset
    assert "Replies (1)" not in client.get("/replies/").content.decode()

    from dashboard.models import Officer

    Officer.objects.filter(user=officers.boset).update(woreda=Woreda.objects.get(name_en="Lume"))
    assert "Roobni" not in client.get("/replies/").content.decode()
    assert client.post(f"/replies/{reply.pk}/read/").status_code == 404


# --- On the dashboard ------------------------------------------------------------------


def test_the_price_is_shown_once_it_is_known(farmers, approved, officers, settings):
    client = Client()
    client.force_login(officers.zone)
    address = f"/batches/{approved.pk}/send/"
    assert "birr" not in client.get(address).content.decode()
    settings.SMS_PRICE_BIRR = Decimal("0.75")
    page = client.get(address).content.decode()
    assert "Send 10 messages to 3 farmers" in page
    assert "About 3 birr for 4 SMS." in page  # 2 in Afaan Oromo, and 2 parts in Amharic


def test_after_sending_the_page_counts_who_it_went_to(farmers, send, gateway):
    """Farmers who join or stop later don't change what happened that week."""
    batch, boset = send(), farmers[0].woreda
    batch.refresh_from_db()
    for number in ("+251911000008", "+251911000009"):
        services.register(NewFarmer(number, "am", boset, "Dire"), Consent.How.FORM)
    services.stop(farmers[0], Consent.How.FORM)
    services.delete(farmers[1], None)
    plan = sending.plan(batch)
    assert (plan.farmers, plan.sms, plan.language_totals) == (3, 4, [1, 2])


def test_officers_see_how_far_the_messages_have_come(farmers, send, gateway, officers):
    gateway.problems = {NUMBERS[0]: Refused("Wrong number")}
    batch = send()
    assert sending.progress(batch) == [("Sent", 2), ("Failed", 1)]
    client = Client()
    client.force_login(officers.zone)
    page = client.get(f"/batches/{batch.pk}/send/").content.decode()
    assert "<li>Failed: 1</li>" in page
