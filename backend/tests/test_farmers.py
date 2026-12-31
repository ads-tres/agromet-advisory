"""Farmers: numbers that stay secret, consent, lists, stopping, exporting and deleting."""

import json
import logging
from io import StringIO

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import connection
from django.test import Client

from advisories import sending
from audit.models import Entry
from farmers import services
from farmers.importing import BadFile, import_farmers
from farmers.models import Consent, ConsentText, Farmer, Household, Leaving
from farmers.phones import InvalidPhone, decrypt, encrypt, lookup, mask, normalise
from farmers.privacy import PhoneFilter
from farmers.services import NewFarmer, NotRegistered, is_stop_word
from geo.models import Woreda

PHONE, FULL = "0911 234567", "+251911234567"


@pytest.fixture
def ready(sample_zone):
    call_command("load_consent_texts", stdout=StringIO())
    return Woreda.objects.get(name_en="Boset")


def add(woreda, phone=PHONE, **details) -> Farmer:
    household = details.pop("household", None)
    new = NewFarmer(phone=phone, language="om", woreda=woreda, kebele="Dire", **details)
    return services.register(new, Consent.How.FORM, household=household)


@pytest.fixture
def signed_in(officers):
    client = Client()
    client.force_login(officers.boset)
    return client


# --- Phone numbers ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "written",
    [
        *("0911234567", "0911 23 45 67", "0911-234-567", "911234567", "251911234567"),
        *("+251911234567", "+251 911 234 567", "00251911234567", "(0911) 234567"),
    ],
)
def test_every_way_of_writing_a_number_becomes_one(written):
    assert normalise(written) == FULL


def test_safaricom_numbers_count_too():
    assert normalise("0712345678") == "+251712345678"


@pytest.mark.parametrize(
    "written", ["", "abc", "091123456", "09112345678", "0111234567", "+254711234567", "0811234567"]
)
def test_other_numbers_are_refused_without_repeating_them(written):
    with pytest.raises(InvalidPhone) as problem:
        normalise(written)
    assert not written or written not in str(problem.value)


def test_numbers_are_encrypted_differently_each_time_but_found_again(settings):
    first, second = encrypt(FULL), encrypt(FULL)
    assert first != second
    assert decrypt(first) == decrypt(second) == FULL
    assert lookup(FULL) == lookup(FULL)
    before = lookup(FULL)
    settings.PHONE_KEY = "another key"
    assert lookup(FULL) != before


def test_mask_hides_numbers_but_not_dates_or_amounts():
    assert mask("Call 0911234567 or +251 712 345 678.") == "Call [phone] or [phone]."
    for harmless in ("2026-06-22 09:15:12", "134 of 160", "farmer 1234567890123", "0111234567"):
        assert mask(harmless) == harmless


# --- The number never shows up ---------------------------------------------------------


def digits_everywhere() -> str:
    """Every row of every table, as text."""
    with connection.cursor() as cursor:
        rows = []
        for table in connection.introspection.table_names(cursor):
            cursor.execute(f'SELECT t::text FROM "{table}" t')
            rows += [row[0] for row in cursor.fetchall()]
    return "\n".join(rows)


def test_the_number_is_not_in_the_database_or_on_a_page(ready, signed_in):
    signed_in.post(
        "/farmers/new/",
        {"phone": PHONE, "language": "om", "woreda": ready.pk, "kebele": "Dire", "agreed": "on"},
    )
    farmer = Farmer.objects.get()
    assert farmer.phone == FULL
    services.stop(farmer, Consent.How.SMS)
    assert "911234567" not in digits_everywhere()
    for page in ("/farmers/", f"/farmers/{farmer.pk}/", f"/farmers/{farmer.pk}/delete/"):
        content = signed_in.get(page).content.decode()
        assert "nds in 567" in content
        assert "234567" not in content.replace(" ", "").replace("0911234567", "")
    assert "234567" not in str(farmer) + repr(farmer)


def test_the_number_is_not_in_the_logs():
    out = StringIO()
    handler = logging.StreamHandler(out)
    handler.addFilter(PhoneFilter())
    logger = logging.getLogger("test.phones")
    logger.addHandler(handler)
    try:
        logger.warning("Sending to %s and %s", FULL, 7)
        logger.warning("GET /send?to=%2B251911234567")
        try:
            int("0911234567x")
        except ValueError:
            logger.exception("Failed for 0911 234567")
    finally:
        logger.removeHandler(handler)
    assert "Sending to [phone] and 7" in out.getvalue()
    assert "911" not in out.getvalue()
    assert "ValueError" in out.getvalue()


def test_every_log_handler_hides_numbers(settings):
    for handler in settings.LOGGING["handlers"].values():
        assert "hide_phones" in handler["filters"]
    for logger in settings.LOGGING["loggers"].values():
        assert logger["handlers"] == ["console"]


@pytest.mark.parametrize("debug", [True, False])
def test_the_number_is_not_on_an_error_page(ready, officers, monkeypatch, settings, debug):
    settings.DEBUG = debug

    def broken(new, *args, **kwargs):
        raise RuntimeError(f"Can't save {new.phone}")

    monkeypatch.setattr(services, "register", broken)
    client = Client(raise_request_exception=False)
    client.force_login(officers.boset)
    form = {"phone": PHONE, "language": "om", "woreda": ready.pk, "kebele": "D", "agreed": "on"}
    response = client.post("/farmers/new/", form)
    assert response.status_code == 500
    page = response.content.decode()
    assert "911234567" not in page
    assert "0911 234567" not in page
    if debug:
        assert "Can&#x27;t save [phone]" in page or "Can&#39;t save [phone]" in page


# --- Registering -----------------------------------------------------------------------


def test_registering_saves_what_was_agreed_and_by_whom(ready, signed_in, officers):
    form = {"phone": PHONE, "language": "om", "woreda": ready.pk, "kebele": " Dire  Dhibbu "}
    form |= {"gender": "woman", "youth": "yes", "agreed": "on"}
    response = signed_in.post("/farmers/new/", form)
    farmer = Farmer.objects.get()
    assert response.url == f"/farmers/{farmer.pk}/"
    assert (farmer.gender, farmer.is_youth, farmer.woreda) == ("woman", True, ready)
    assert farmer.household.kebele.name_en == "Dire Dhibbu"
    consent = farmer.consent
    assert (consent.how, consent.recorded_by) == ("form", officers.boset)
    assert consent.text == ConsentText.objects.get(language="om")
    entry = Entry.objects.get(action="farmer.registered")
    assert entry.summary == f"Registered farmer {farmer.pk} in Boset"


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ({"agreed": None}, "has to agree before you can save"),
        ({"phone": "0111234567"}, "an Ethiopian mobile number"),
        ({"language": None}, "This field is required"),
        ({"kebele": ""}, "This field is required"),
    ],
)
def test_nothing_is_saved_without_consent_or_details(ready, signed_in, change, problem):
    form = {"phone": PHONE, "language": "om", "woreda": ready.pk, "kebele": "D", "agreed": "on"}
    form = {name: value for name, value in (form | change).items() if value is not None}
    page = signed_in.post("/farmers/new/", form).content.decode()
    assert problem in page
    assert not Farmer.objects.exists()


def test_an_officer_registers_only_in_their_own_woreda(ready, signed_in):
    lume = Woreda.objects.get(name_en="Lume")
    form = {"phone": PHONE, "language": "om", "woreda": lume.pk, "kebele": "D", "agreed": "on"}
    assert signed_in.post("/farmers/new/", form).status_code == 200
    assert not Farmer.objects.exists()
    other = add(lume)
    for page in ("", "stop/", "export/", "delete/"):
        assert signed_in.post(f"/farmers/{other.pk}/{page}").status_code == 404
    household = signed_in.get(f"/farmers/new/?household={other.household_id}")
    assert household.status_code == 404
    assert "nds in 567" not in signed_in.get("/farmers/").content.decode()


def test_the_same_number_is_registered_once_however_it_is_written(ready):
    add(ready)
    with pytest.raises(NotRegistered, match="already registered") as problem:
        add(ready, phone="+251-911-234-567")
    assert "911" not in str(problem.value)


def test_a_household_has_room_for_two_phones(ready, signed_in):
    first = add(ready)
    page = signed_in.get(f"/farmers/{first.pk}/").content.decode()
    assert "Add the second phone in this household" in page
    form = {"phone": "0922345678", "language": "am", "agreed": "on"}
    signed_in.post("/farmers/new/", form | {"household": first.household_id})
    assert first.household.farmers.count() == 2
    with pytest.raises(NotRegistered, match="already has two"):
        add(ready, phone="0933456789", household=first.household)
    page = signed_in.get(f"/farmers/{first.pk}/").content.decode()
    assert "ends in 678" in page
    assert "Add the second phone" not in page


# --- Stopping, exporting, deleting -----------------------------------------------------


@pytest.mark.parametrize("word", ["STOP", "stop.", "አቁም", "አቁም።", "Dhaabi", " DHAABI! "])
def test_stop_words(word):
    assert is_stop_word(word)


@pytest.mark.parametrize("word", ["", "1", "don't stop the rain", "nonstop", "dhaabbata"])
def test_other_words_do_not_stop_anything(word):
    assert not is_stop_word(word)


def test_stopping_ends_messages_and_agreeing_again_restarts_them(ready):
    farmer = add(ready)
    assert Farmer.objects.reachable().count() == 1
    assert services.stop(farmer, Consent.How.SMS) is True
    assert services.stop(farmer, Consent.How.SMS) is False
    assert Farmer.objects.reachable().count() == 0
    again = add(ready)
    assert again.pk == farmer.pk
    assert again.consents.count() == 2
    assert Farmer.objects.reachable().count() == 1  # counted once, not twice


def test_a_farmer_can_get_everything_we_keep(ready, signed_in):
    farmer = add(ready, name="Chaltu")
    response = signed_in.post(f"/farmers/{farmer.pk}/export/")
    data = json.loads(response.content)
    assert (data["phone"], data["name"], data["kebele"]) == (FULL, "Chaltu", "Dire")
    assert "DHAABI" in data["consents"][0]["agreed_to"]
    assert response["Cache-Control"] == "no-store"
    assert Entry.objects.filter(action="farmer.exported").exists()
    assert signed_in.get(f"/farmers/{farmer.pk}/export/").status_code == 405


def test_deleting_leaves_only_a_count(ready, signed_in):
    farmer = add(ready, name="Chaltu")
    assert "Chaltu" not in signed_in.get(f"/farmers/{farmer.pk}/delete/").content.decode()
    signed_in.post(f"/farmers/{farmer.pk}/delete/")
    assert not Farmer.objects.exists()
    assert not Household.objects.exists()
    assert not Consent.objects.exists()
    assert Leaving.objects.get(woreda=ready).count == 1
    everything = digits_everywhere()
    assert "Chaltu" not in everything
    services.delete(add(ready), None)
    assert Leaving.objects.get(woreda=ready).count == 2


# --- Lists -----------------------------------------------------------------------------

GOOD = (
    "phone,name,language,woreda,kebele,gender,youth,consent\n0911234567,A,Oromo,Boset,Dire,f,no,yes"
)


def test_a_list_saves_good_rows_and_explains_the_others(ready, officers):
    rows = [
        GOOD,
        "0922345678,,Amharic,boset,Dire,,,YES",
        "0911 23 45 67,,Oromo,Boset,Dire,,,yes",  # the same number as the first
        "12345,,Oromo,Boset,Dire,,,yes",
        "0933456789,,Oromo,Boset,Dire,,,no",
        "0933456789,,French,Boset,Dire,,,yes",
        "0933456789,,Oromo,Lume,Dire,,,yes",
        "0933456789,,Oromo,Boset,,,,yes",
        "0933456789,,Oromo,Boset,Dire,,maybe,yes",
        ",,,,,,,",
    ]
    report = import_farmers("\n".join(rows).encode(), [ready], officers.boset)
    assert report.saved == 2
    assert [number for number, _ in report.problems] == [4, 5, 6, 7, 8, 9, 10]
    problems = " ".join(problem for _, problem in report.problems)
    for words in (
        "already registered",
        "mobile number",
        "hasn't agreed",
        "Language: use",
        "woreda",
    ):
        assert words in problems
    assert "0933456789" not in problems
    assert Consent.objects.filter(how="import", recorded_by=officers.boset).count() == 2


@pytest.mark.parametrize(
    ("content", "problem"),
    [
        (b"phone,name\n", "columns are missing: language, woreda, kebele, consent"),
        (b"", "columns are missing"),
        ("ስልክ".encode("utf-16"), "CSV UTF-8"),
    ],
)
def test_a_file_that_cannot_be_read_says_why(ready, content, problem):
    with pytest.raises(BadFile, match=problem):
        import_farmers(content, [ready], None)


def test_the_list_page_and_its_example(ready, signed_in):
    file = SimpleUploadedFile("farmers.csv", ("\ufeff" + GOOD).encode())
    page = signed_in.post("/farmers/import/", {"file": file}).content.decode()
    assert "1 farmer registered." in page
    example = signed_in.get("/farmers/import/example.csv").content
    # Adding the example itself registers nobody.
    report = import_farmers(example, [ready], None)
    assert (report.saved, len(report.problems)) == (0, 1)


def test_searching_by_number_keeps_it_out_of_the_address(ready, signed_in):
    add(ready, name="Chaltu")
    add(ready, phone="0922345678", name="Tolasa")
    page = signed_in.post("/farmers/", {"q": "0911-234567"}).content.decode()
    assert "Chaltu" in page
    assert "Tolasa" not in page
    assert "Tolasa" in signed_in.post("/farmers/", {"q": "tola"}).content.decode()
    form = signed_in.get("/farmers/").content.decode()
    assert '<form method="post" class="search">' in form


# --- Demo farmers and sending ----------------------------------------------------------


def test_demo_farmers_have_numbers_that_cannot_exist(sample_zone):
    call_command("seed_demo_farmers", stdout=StringIO())
    call_command("seed_demo_farmers", stdout=StringIO())  # safe to run again
    farmers = Farmer.objects.all()
    assert len(farmers) == 300
    assert all(farmer.is_demo for farmer in farmers)
    for farmer in farmers:
        with pytest.raises(InvalidPhone):
            normalise(farmer.phone)
    women = Farmer.objects.filter(gender="woman").count()
    assert 90 < women < 160
    assert Farmer.objects.values("household__kebele__woreda").distinct().count() == 10


def test_sending_counts_only_farmers_who_agreed(ready, demo):
    from datetime import date

    from advisories.batches import make_weekly

    first, second = add(ready), add(ready, phone="0922345678")
    add(ready, phone="0933456789")
    services.stop(second, Consent.How.SMS)
    Farmer.objects.filter(pk=first.pk).update(language="am")
    batch = make_weekly(demo, date(2026, 6, 22))
    batch.messages.update(status="approved")
    row = next(row for row in sending.plan(batch).rows if row.message.woreda == ready)
    assert row.farmers == {"am": 1, "om": 1}
    assert row.sms == 3  # two parts in Amharic, one in Afaan Oromo


def test_changed_consent_text_is_a_new_version(ready):
    ConsentText.objects.filter(language="om").update(text="Older words")
    call_command("load_consent_texts", stdout=StringIO())
    versions = ConsentText.objects.filter(language="om")
    assert [text.version for text in versions] == [2, 1]
    ConsentText.objects.filter(version=2).update(text="Checked words", checked_by="A lawyer")
    call_command("load_consent_texts", stdout=StringIO())
    assert ConsentText.objects.filter(language="om").count() == 2
