"""The words farmers get: dates, lengths, blanks, checks by a speaker, and sources."""

import re
from datetime import date, timedelta
from io import StringIO

import pytest
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.urls import reverse

from advisories.engine import Advisory, Confidence
from advisories.languages import (
    AMHARIC,
    LANGUAGES,
    OROMO,
    day_range,
    ethiopian,
    join,
    long_day_range,
)
from advisories.management.commands.export_translations import EXAMPLES
from advisories.messages import SMS, VOICE, MissingText, Texts, is_official, radio_script, render
from advisories.models import MessageText
from advisories.sms import MOST_PARTS, describe, measure, plain, too_long
from climate.models import ForecastDay
from geo.models import Woreda

TODAY = date(2026, 6, 22)  # a Monday, 15 Sene 2018


def on(days: int) -> date:
    return TODAY + timedelta(days=days)


def advisory(action="heavy_rain", start=0, end=4, sure=Confidence.LIKELY, today=TODAY) -> Advisory:
    product = next(product for product, name, _ in EXAMPLES if name == action)
    # Three of the longest day names, for the outlook that lists them.
    rainy = [today + timedelta(days=n) for n in range(7)]
    rainy = [day.isoformat() for day in rainy if day.weekday() in (1, 4, 6)]
    first, last = today + timedelta(days=start), today + timedelta(days=end)
    evidence = {"season": "Belg", "rainy_dates": rainy}
    return Advisory(product, first, last, sure, action, evidence)


@pytest.fixture
def texts(sample_zone):
    call_command("load_message_texts", stdout=StringIO())
    call_command("load_consent_texts", stdout=StringIO())


# --- Dates -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("day", "expected"),
    [
        (date(2007, 9, 12), (2000, 1, 1)),  # the Ethiopian millennium
        (date(2026, 9, 11), (2019, 1, 1)),
        (date(2027, 9, 11), (2019, 13, 6)),  # a leap year has a sixth day
        (date(2027, 9, 12), (2020, 1, 1)),
        (date(2026, 6, 22), (2018, 10, 15)),
        (date(2027, 1, 7), (2019, 4, 29)),  # Christmas, 29 Tahsas
        (date(2000, 1, 1), (1992, 4, 22)),
    ],
)
def test_ethiopian_dates(day, expected):
    assert ethiopian(day) == expected


@pytest.mark.parametrize(
    ("start", "end", "amharic", "oromo"),
    [
        (2, 2, "ረቡዕ", "Roobii"),
        (0, 4, "ከሰኞ እስከ ዓርብ", "Wiixata-Jimaata"),
        (0, 6, "ከሰኞ እስከ እሑድ", "Wiixata-Dilbata"),
        (0, 7, "እስከ ሰኔ 22", "hanga Waxabajjii 22"),
        (2, 8, "ከረቡዕ እስከ ሰኔ 23", "Roobii hanga Waxabajjii 23"),
        (-3, 1, "ከሰኞ እስከ ማክሰኞ", "Wiixata-Kibxata"),  # already begun: from today
        (-3, 0, "ሰኞ", "Wiixata"),
    ],
)
def test_days_in_few_words(start, end, amharic, oromo):
    assert day_range(on(start), on(end), TODAY, AMHARIC) == amharic
    assert day_range(on(start), on(end), TODAY, OROMO) == oromo


def test_days_with_dates_for_reading_aloud():
    assert long_day_range(on(0), on(1), TODAY, AMHARIC) == "ከሰኞ ሰኔ 15 እስከ ማክሰኞ ሰኔ 16"
    assert long_day_range(on(0), on(0), TODAY, OROMO) == "Wiixata Waxabajjii 15"


def test_lists_of_days():
    assert join(["a", "b", "c"], OROMO) == "a, b fi c"
    assert join(["ሰኞ", "ዓርብ"], AMHARIC) == "ሰኞ እና ዓርብ"
    assert (join(["a"], OROMO), join([], OROMO)) == ("a", "")


# --- Length of an SMS ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "letters", "parts"),
    [
        ("a" * 160, 160, 1),
        ("a" * 161, 161, 2),
        ("a" * 306, 306, 2),
        ("a" * 307, 307, 3),
        ("[" * 80, 160, 1),  # square brackets take two places
        ("ሀ" * 70, 70, 1),
        ("ሀ" * 71, 71, 2),
        ("ሀ" * 134, 134, 2),
        ("ሀ" * 135, 135, 3),
        ("a" * 70 + "ሀ", 71, 2),  # one Ethiopic letter changes the whole message
        ("", 0, 1),
    ],
)
def test_sms_parts(text, letters, parts):
    size = measure(text)
    assert (size.letters, size.parts) == (letters, parts)


def test_a_curly_apostrophe_is_made_straight():
    curly = "Ada’aa: " + "a" * 100
    assert measure(curly).parts == 2
    assert measure(plain(curly)).parts == 1
    assert plain("“Boo‘oo”  – …") == '"Boo\'oo" - ...'


def test_a_length_in_words_for_officers():
    assert describe("", AMHARIC) == "0 of 134 characters, 1 SMS"
    assert describe("a" * 161, OROMO) == "161 of 160 characters, 2 SMS"
    assert too_long("a" * 161, OROMO) == ["Too long: 161 of 160 characters, 2 SMS."]
    assert too_long("a" * 160, OROMO) == []
    # A stray letter from another script is easier to replace than to shorten around.
    assert too_long("a" * 90 + "ሀ", OROMO) == [
        "Replace ሀ: with it, only 70 characters fit in an SMS."
    ]


# --- Whole messages --------------------------------------------------------------------


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("official", [True, False])
def test_every_message_fits_for_every_demo_woreda(texts, language, official):
    loaded = Texts()
    for woreda in Woreda.objects.for_farmers():
        for _, action, _ in EXAMPLES:
            for sure in Confidence:
                found = advisory(action, sure=sure)
                message = render(found, woreda, language, SMS, TODAY, official, loaded)
                assert measure(message.text).parts <= MOST_PARTS[language], message.text
                assert woreda.name_in(language) in message.text
                assert "{" not in message.text


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_longest_message_fits_on_any_day_of_the_year(texts, language):
    loaded = Texts()
    woreda = max(Woreda.objects.for_farmers(), key=lambda w: len(w.name_in(language)))
    # The furthest days each rule can reach, from the rule settings.
    furthest = {"heavy_rain": (3, 4), "rain_onset": (6, 10), "rain_onset_wait": (6, 10)}
    furthest |= {"dry_spell": (6, 15), "harvest_window": (6, 15)}
    longest = 0
    for number in range(0, 366, 3):
        # The small rains have the longest name, so count from February.
        today = date(2027, 2, 1) + timedelta(days=number)
        for _, action, _ in EXAMPLES:
            start, end = furthest.get(action, (0, 6))
            found = advisory(action, start, end, Confidence.VERY_LIKELY, today)
            message = render(found, woreda, language, SMS, today, True, loaded)
            longest = max(longest, measure(message.text).letters)
            assert not too_long(message.text, language), message.text
    assert longest <= {AMHARIC: 134, OROMO: 160}[language]


@pytest.mark.parametrize("language", LANGUAGES)
def test_a_voice_call_takes_about_30_seconds(texts, language):
    woreda = Woreda.objects.for_farmers().first()
    for _, action, _ in EXAMPLES:
        message = render(advisory(action), woreda, language, VOICE, TODAY, True)
        assert not [b for b in message.blockers if "30 seconds" in b], message.text


def test_no_rain_never_reads_as_a_high_chance_of_rain(texts):
    woreda = Woreda.objects.for_farmers().first()
    dry = render(advisory("dry_spell"), woreda, OROMO, SMS, TODAY, True).text
    wet = render(advisory("heavy_rain"), woreda, OROMO, SMS, TODAY, True).text
    assert "carraan goguu guddaa" in dry
    assert "(carraa guddaa)" in wet


def test_messages_name_emi_only_for_its_own_forecasts(texts):
    woreda = Woreda.objects.for_farmers().first()
    for source, official in [("Open-Meteo", False), ("Sample", False), ("EMI", True)]:
        ForecastDay.objects.all().delete()
        ForecastDay.objects.create(
            woreda=woreda, source=source, issued_on=TODAY, date=TODAY, rain_mm=0
        )
        assert is_official(woreda, TODAY) is official
    demo = render(advisory(), woreda, AMHARIC, SMS, TODAY, False).text
    real = render(advisory(), woreda, AMHARIC, SMS, TODAY, True).text
    assert demo.endswith("-ለሙከራ ብቻ")
    assert real.endswith("-ሚቲዎሮሎጂ")


def test_radio_script_groups_woredas_with_the_same_message(texts, sample_zone):
    first, second, third = Woreda.objects.for_farmers()[:3]
    same = advisory("heavy_rain")
    script = radio_script(
        sample_zone, {first: same, second: advisory("dry_spell"), third: same}, OROMO, TODAY, False
    )
    parts = script.text.split("\n\n")
    assert len(parts) == 4  # opening, two groups, closing
    assert f"{first.name_om} fi {third.name_om}:" in parts[1]
    assert "Shawaa Bahaa" in parts[0]
    assert "raaga ofiisaa miti" in parts[3]


# --- Checked by a person ---------------------------------------------------------------


def test_drafts_and_unapproved_advice_block_real_sending(texts):
    woreda = Woreda.objects.for_farmers().first()
    message = render(advisory(), woreda, OROMO, SMS, TODAY, True)
    assert "Not checked by a speaker yet" in message.blockers[0]
    assert "Advice not approved yet" in message.blockers[1]

    MessageText.objects.update(status="reviewed", reviewed_by="A", reviewed_on=TODAY)
    message = render(advisory(), woreda, OROMO, SMS, TODAY, True)
    assert message.blockers == ["Advice not approved yet: Action: heavy_rain (Afaan Oromo)"]

    MessageText.objects.filter(kind="action").update(approved_by="Zone office")
    assert render(advisory(), woreda, OROMO, SMS, TODAY, True).blockers == []


def test_changing_the_words_sends_a_text_back_to_draft(texts):
    MessageText.objects.update(status="reviewed", reviewed_by="A", reviewed_on=TODAY)
    text = MessageText.objects.filter(kind="action", language=OROMO).first()
    text.approved_by = "Zone office"
    text.save()
    assert text.is_reviewed  # the words are the same
    text.text += " Galatoomaa."
    text.save(update_fields=["text"])
    text.refresh_from_db()
    assert (text.status, text.reviewed_by, text.reviewed_on) == ("draft", "", None)


@pytest.mark.parametrize(
    ("changes", "problem"),
    [
        ({"text": "{days} {phone}"}, "can't be used here: {phone}"),
        ({"text": "{woreda.zone}"}, "can't be used here: {woreda.zone}"),
        ({"status": "reviewed"}, "Say who checked this text"),
    ],
)
def test_a_statement_is_checked_before_it_is_saved(texts, changes, problem):
    text = MessageText.objects.get(kind="statement", key="heavy_rain", language=OROMO)
    for name, value in changes.items():
        setattr(text, name, value)
    with pytest.raises(ValidationError, match=re.escape(problem)):
        text.full_clean()


def test_a_frame_must_keep_all_its_blanks(texts):
    frame = MessageText.objects.get(kind="frame", key="sms", language=OROMO)
    frame.text = "{woreda}: {statement} {action}"
    with pytest.raises(ValidationError, match="are missing: {confidence}, {source}"):
        frame.full_clean()


def test_every_action_has_a_source_from_emi_and_no_amounts(texts):
    actions = MessageText.objects.filter(kind="action")
    assert actions.count() == 2 * len(EXAMPLES)
    for action in actions:
        assert "EMI" in action.source
        assert action.source_url.startswith("https://www.ethiomet.gov.et/")
        assert not re.search(r"\d", action.text), "no rates or doses in our own words"
        action.source = ""
        with pytest.raises(ValidationError, match="Say where this advice comes from"):
            action.full_clean()


def test_loading_again_keeps_corrections(texts):
    MessageText.objects.filter(key="dry_spell", kind="action").update(text="Better words")
    out = StringIO()
    call_command("load_message_texts", stdout=out)
    assert "0 texts added, 62 already there" in out.getvalue()
    assert MessageText.objects.filter(text="Better words").count() == 2


def test_a_missing_text_is_reported_not_guessed(texts):
    MessageText.objects.filter(key="heavy_rain", language=OROMO).delete()
    with pytest.raises(MissingText, match="No Afaan Oromo text for statement heavy_rain"):
        render(advisory(), Woreda.objects.for_farmers().first(), OROMO, SMS, TODAY, True)


def test_the_page_for_translators_has_every_text(texts, tmp_path):
    page = tmp_path / "translations.md"
    call_command("export_translations", output=page, stdout=StringIO())
    written = page.read_text(encoding="utf-8")
    for text in MessageText.objects.all():
        assert f"| {text.meaning} | {text.text} | Draft |  |" in written
    assert "Adaamii Tulluu Jiddoo Kombolchaa" in written


def test_texts_can_be_checked_in_the_admin(texts, admin_client):
    assert admin_client.get(reverse("admin:advisories_messagetext_changelist")).status_code == 200
    text = MessageText.objects.get(kind="action", key="heavy_rain", language=AMHARIC)
    url = reverse("admin:advisories_messagetext_change", args=[text.pk])
    form = {"text": text.text, "source": text.source, "source_url": text.source_url}
    checked = {"status": "reviewed", "reviewed_by": "Almaz", "reviewed_on": "2027-01-10"}
    assert admin_client.post(url, form | checked | {"approved_by": ""}).status_code == 302
    text.refresh_from_db()
    assert (text.is_reviewed, text.reviewed_by) == (True, "Almaz")
