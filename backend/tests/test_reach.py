"""Reach: the totals of a small example worked out by hand, and hidden small groups."""

import csv
import io
from datetime import date, datetime, timedelta
from io import StringIO

import pytest
from django.core.management import CommandError, call_command
from django.test import Client
from django.utils import timezone

from advisories.models import Batch, Message
from config.clock import monday_of
from dashboard.reach import Numbers, count_weeks, hide, total, weeks_until
from farmers.models import Consent, Farmer, Household
from farmers.services import consent_text
from geo.models import Kebele, Woreda
from messaging.models import OutboundMessage

MONDAY = date(2026, 6, 22)
Status = OutboundMessage.Status


@pytest.fixture
def example(sample_zone):
    """Two woredas over two weeks.

    Boset has 12 farmers: 6 women, and 5 young people of whom 2 are women.
    Lume has 6 farmers: 3 women, nobody young. One Lume farmer stopped on 24 June.

    Week of 22 June: everyone in Boset was sent the message. One failed, 11 got
    it, 7 answered and 5 found it useful. In Lume nothing was sent.
    """
    call_command("load_consent_texts", stdout=StringIO())
    boset, lume = (Woreda.objects.get(name_en=name) for name in ("Boset", "Lume"))
    number = 0

    def add(woreda, woman, young) -> Farmer:
        nonlocal number
        number += 1
        kebele, _ = Kebele.objects.get_or_create(woreda=woreda, name_en="Dire")
        farmer = Farmer(
            household=Household.objects.create(kebele=kebele),
            language="om",
            gender="woman" if woman else "man",
            is_youth=young,
        )
        farmer.phone = f"+2519110000{number:02}"
        farmer.save()
        given = timezone.make_aware(datetime(2026, 6, 1, 9))
        Consent.objects.create(farmer=farmer, text=consent_text("om"), given_at=given, how="form")
        return farmer

    in_boset = [add(boset, woman=n < 6, young=n in (0, 1, 6, 7, 8)) for n in range(12)]
    in_lume = [add(lume, woman=n < 3, young=False) for n in range(6)]
    in_lume[0].consents.update(withdrawn_at=timezone.make_aware(datetime(2026, 6, 24, 9)))

    def message(kind, woreda, day=MONDAY) -> Message:
        batch = Batch.objects.create(zone=sample_zone, kind=kind, day=day, status="sent")
        return Message.objects.create(
            batch=batch, woreda=woreda, product="weekly_outlook", start=day, end=day
        )

    weekly, alert = message("weekly", boset), message("urgent", boset)
    now = timezone.now()
    for n, farmer in enumerate(in_boset):
        details = {"farmer": farmer, "language": "om", "gender": farmer.gender}
        details |= {"is_youth": farmer.is_youth, "sent_at": now}
        answer = {1: True, 2: True, 3: True, 6: True, 7: True, 8: False, 9: False}.get(n)
        status = Status.FAILED if n == 0 else Status.DELIVERED
        OutboundMessage.objects.create(message=weekly, status=status, useful=answer, **details)
        # An alert to the same people must not be counted again.
        OutboundMessage.objects.create(message=alert, status=Status.DELIVERED, **details)
    return boset, lume


def test_the_example_adds_up(example):
    boset, lume = example
    before, week = weeks_until(MONDAY, 2)
    weeks = count_weeks([boset, lume], [before, week])

    # registered, sent, delivered, answered, useful
    assert weeks[week][boset.pk]["all"] == Numbers(12, 12, 11, 7, 5)
    assert weeks[week][boset.pk]["women"] == Numbers(6, 6, 5, 3, 3)
    assert weeks[week][boset.pk]["youth"] == Numbers(5, 5, 4, 4, 3)
    assert weeks[week][lume.pk]["all"] == Numbers(5, 0, 0, 0, 0)  # one stopped that week
    assert total(weeks[week])["all"] == Numbers(17, 12, 11, 7, 5)
    assert total(weeks[week])["women"] == Numbers(8, 6, 5, 3, 3)
    # The week before, nobody had stopped yet and nothing was sent.
    assert total(weeks[before])["all"] == Numbers(18, 0, 0, 0, 0)


def test_messages_that_were_ready_late_count_for_their_week(example):
    """On Thursday the forecast finally came. Those farmers were reached this week too."""
    Batch.objects.filter(kind="weekly").update(day=MONDAY + timedelta(days=3))
    before, week = weeks_until(MONDAY, 2)
    weeks = count_weeks(example, [before, week])
    assert total(weeks[week])["all"] == Numbers(17, 12, 11, 7, 5)
    assert total(weeks[before])["all"].sent == 0


@pytest.mark.parametrize(("count", "shown"), [(0, 0), (1, None), (4, None), (5, 5), (100, 100)])
def test_groups_under_five_are_hidden(count, shown):
    assert hide(count) == shown


def test_weeks_begin_on_monday():
    assert monday_of(date(2026, 6, 28)) == MONDAY
    assert weeks_until(date(2026, 6, 24), 3) == [date(2026, 6, 8), date(2026, 6, 15), MONDAY]


@pytest.fixture
def zone_officer(officers, settings) -> Client:
    settings.DEMO_DATE = MONDAY + timedelta(days=9)  # the next week, before its message is sent
    client = Client()
    client.force_login(officers.zone)
    return client


def test_the_page_shows_the_newest_week_that_was_sent(example, zone_officer):
    page = zone_officer.get("/reach/").content.decode()
    assert "Week of 22 to 28 June 2026" in page
    assert "Week of 22 June: 11" in page  # the bar's words
    women = zone_officer.get("/reach/?group=women").content.decode()
    assert "under 5" in women  # 3 women answered


def test_small_numbers_are_not_anywhere_on_the_pages(example, zone_officer):
    page = zone_officer.get("/reach/?group=youth").content.decode()
    table = page.split("<tbody>")[1].split("</table>")[0]
    assert ">4<" not in table
    assert ">3<" not in table
    assert "Week of 22 June: under 5" in page  # 4 young people got it, so there's no bar


def test_the_download_hides_small_groups_too(example, zone_officer):
    content = zone_officer.get("/reach/reach.csv").content.decode("utf-8-sig")
    rows = [r for r in csv.DictReader(io.StringIO(content)) if r["week from"] == "2026-06-22"]
    boset = {row["group"]: row for row in rows if row["woreda"] == "Boset"}
    assert boset["Everyone"]["delivered"] == "11"
    assert boset["Women"]["answered"] == "under 5"
    assert boset["Young people"]["delivered"] == "under 5"


def test_a_woreda_officer_sees_only_their_woreda(example, zone_officer, officers):
    client = Client()
    client.force_login(officers.boset)
    for page in ("/reach/", "/reach/summary/", "/reach/reach.csv"):
        content = client.get(page).content.decode()
        assert "Boset" in content
        assert "Lume" not in content


def test_the_page_to_print(example, zone_officer, settings):
    page = zone_officer.get("/reach/summary/").content.decode()
    assert "<b>17</b>" in page.replace("\n", "")
    assert "7 farmers answered, and 5 of them found the message useful." in page
    assert "1 alert or warning went out" in page
    assert "not real results" not in page
    settings.DEMO_MODE = True
    assert "not real results" in zone_officer.get("/reach/summary/").content.decode()


# --- For ministry systems --------------------------------------------------------------


def test_the_api_gives_totals_with_the_right_key(example, client, settings):
    settings.DEMO_DATE = MONDAY
    assert client.get("/api/reach").status_code == 401
    assert client.get("/api/reach", headers={"X-API-Key": ""}).status_code == 401
    settings.REACH_API_KEY = "a-key"
    assert client.get("/api/reach", headers={"X-API-Key": "guess"}).status_code == 401
    answer = client.get("/api/reach?weeks=1", headers={"X-API-Key": "a-key"})
    assert answer.json() == {
        "woredas": 10,
        "hidden_below": 5,
        "is_demo": False,
        "weeks": [
            {
                "week_from": "2026-06-22",
                "everyone": {
                    "registered": 17,
                    "sent": 12,
                    "delivered": 11,
                    "answered": 7,
                    "useful": 5,
                },
                "women": {
                    "registered": 8,
                    "sent": 6,
                    "delivered": 5,
                    "answered": None,
                    "useful": None,
                },
                "young_people": {
                    "registered": 5,
                    "sent": 5,
                    "delivered": None,
                    "answered": None,
                    "useful": None,
                },
            }
        ],
    }


# --- A demo's past weeks ---------------------------------------------------------------


def test_past_weeks_can_be_made_up_only_in_a_demo(demo, settings):
    with pytest.raises(CommandError, match="DEMO_MODE"):
        call_command("simulate_demo_weeks", stdout=StringIO())
    settings.DEMO_MODE = True
    call_command("seed_demo_farmers", stdout=StringIO())
    for _ in range(2):  # safe to run again
        call_command("simulate_demo_weeks", weeks=3, stdout=StringIO())
    assert Batch.objects.count() == 3
    weeks = count_weeks(Woreda.objects.for_farmers(), weeks_until(MONDAY, 4))
    totals = [total(week)["all"] for week in weeks.values()]
    for numbers in totals[:3]:
        assert numbers.registered >= numbers.sent > numbers.delivered > numbers.answered > 0
    assert totals[3].sent == 0  # this week is left for the officer
    # Nobody got a message before they had registered.
    for sms in OutboundMessage.objects.select_related("farmer").prefetch_related(
        "farmer__consents"
    ):
        assert sms.farmer.consent.given_at <= sms.sent_at
