"""The bot for development agents, talked to with made-up Telegram updates and no token."""

import csv
import io
import json
from datetime import date, timedelta
from io import StringIO

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import CommandError, call_command
from django.test import Client
from django.utils import timezone

from advisories import sending, workflow
from advisories.batches import make_weekly
from advisories.languages import LANGUAGES
from advisories.models import MessageText
from audit.models import Entry
from farmers.models import Farmer
from geo.models import Woreda
from telegram_bot import tasks
from telegram_bot.models import Agent, FieldReport, VoiceNote
from telegram_bot.texts import all_texts, say
from tests.fake_telegram import PHOTO, FakeServer, Phone

TODAY = date(2026, 6, 22)


@pytest.fixture(autouse=True)
def _photos_in_a_temporary_folder(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def boset(sample_zone) -> Woreda:
    for command in ("load_consent_texts", "load_sample_calendar"):
        call_command(command, stdout=StringIO())
    return Woreda.objects.get(name_en="Boset")


@pytest.fixture
def agent(boset) -> Agent:
    return Agent.objects.create(name="Dawit", woreda=boset, telegram_id=555, language="en")


@pytest.fixture
def phone(agent) -> Phone:
    return Phone(agent.telegram_id)


@pytest.fixture
def signed_in(officers) -> Client:
    client = Client()
    client.force_login(officers.boset)
    return client


# --- Linking ---------------------------------------------------------------------------


def test_strangers_are_told_politely_in_three_languages(boset):
    stranger = Phone(1)
    for words in ("hello", "/start", "/messages", "/start WRONG123"):
        [answer] = stranger.write(words)
        assert "woreda office" in answer
        assert "waajjira aanaa" in answer.lower()
    assert not Agent.objects.exists()


def test_a_code_links_one_account_once(boset):
    agent = Agent.objects.create(name="Dawit", woreda=boset)
    code = agent.new_code()
    first = Phone(1)
    welcome, question = first.write(f"/start {code.lower()}")
    assert "Dawit" in welcome
    assert "Boosat" in welcome
    assert "Afaan kamiin" in question
    answers = first.press("English")
    assert answers[0] == "Welcome, Dawit. You're linked to Boset woreda."

    agent.refresh_from_db()
    assert (agent.telegram_id, agent.language, agent.code) == (1, "en", None)
    assert "doesn't work" in Phone(2).write(f"/start {code}")[0]
    assert Entry.objects.filter(action="agent.linked").count() == 1


def test_an_old_code_does_not_work(boset):
    agent = Agent.objects.create(name="Dawit", woreda=boset)
    code = agent.new_code()
    Agent.objects.update(code_until=timezone.now() - timedelta(minutes=1))
    assert "doesn't work" in Phone(1).write(f"/start {code}")[0]


def test_an_agent_who_is_switched_off_gets_nothing(agent, phone):
    Agent.objects.update(is_active=False)
    assert phone.write("/report") == ["Your access was switched off. Ask your woreda office."]


def test_groups_are_ignored(agent, phone):
    assert phone.write("/messages", chat="group") == []


# --- Reports ---------------------------------------------------------------------------


def test_reporting_rain(agent, phone):
    phone.write("Report from the field")
    phone.press("Rain")
    phone.press("Heavy, with damage")
    answers = phone.write("Hail too. Call 0911234567")
    assert answers[0] == "Thank you. Your report was sent to the woreda office."
    report = FieldReport.objects.get()
    assert (report.kind, report.rain, report.woreda) == ("rain", "heavy", agent.woreda)
    assert report.note == "Hail too. Call [phone]"
    assert report.what == "Heavy rain with damage"


def test_reporting_planting(agent, phone):
    phone.write("/report")
    phone.press("Planting")
    phone.press("Teff")
    phone.press("About half")
    phone.press("Skip")
    report = FieldReport.objects.get()
    assert (report.crop.name_en, report.planted_percent, report.note) == ("Teff", 50, "")
    assert report.what == "Teff: 50% of the land planted"


def test_reporting_a_pest_with_photo_and_place(agent, phone):
    phone.write("/report")
    phone.press("Pest or disease")
    phone.press("Maize")
    assert "Where is it?" in phone.send_photo()[0]
    phone.share_place(8.62, 39.51)
    answers = phone.write("Holes in the leaves")
    # One answer, and nothing about what it is or what to do.
    assert answers[0] == "Thank you. Your report was sent to the woreda office."
    assert answers[1:] == ["What would you like to do?"]
    report = FieldReport.objects.get()
    assert report.photo.read() == PHOTO
    assert (round(report.point.y, 2), round(report.point.x, 2)) == (8.62, 39.51)
    assert report.what == "Maize: possible pest or disease"
    assert report.status == "new"


def test_a_pest_report_works_without_photo_and_with_a_written_place(agent, phone):
    phone.write("/report")
    phone.press("Pest or disease")
    phone.press("Another crop")
    phone.press("Skip")
    phone.write("Dire")
    phone.press("Skip")
    report = FieldReport.objects.get()
    assert (report.crop, report.photo.name, report.place, report.point) == (None, "", "Dire", None)


@pytest.mark.parametrize("language", ["am", "om"])
def test_the_whole_conversation_works_in_farmers_languages(agent, phone, language):
    Agent.objects.update(language=language)
    assert phone.write(say("menu_report", language)) == [say("ask_kind", language)]
    phone.press(say("kind_pest", language))
    phone.press({"am": "ጤፍ", "om": "Xaafii"}[language])
    phone.press(say("skip", language))
    phone.write("Dire")
    assert phone.press(say("skip", language))[0] == say("report_saved", language)
    assert FieldReport.objects.get().crop.name_en == "Teff"


# --- Answers that don't fit ------------------------------------------------------------


def test_a_wrong_kind_of_answer_repeats_the_question(agent, phone):
    phone.write("/report")
    assert phone.write("I don't know") == [
        "I didn't understand that.",
        "What do you want to report?",
    ]
    phone.press("Pest or disease")
    assert "Which crop?" in phone.send_photo()[-1]
    assert not FieldReport.objects.exists()


def test_a_button_from_an_earlier_question_changes_nothing(agent, phone):
    phone.write("/report")
    phone.press("Rain")
    answers = phone.press("", data="crop:1")
    assert answers == [
        "That button belongs to an earlier question.",
        "How much rain fell in the last 24 hours?",
    ]
    phone.write("/cancel")
    assert "earlier question" in phone.press("", data="rain:good")[0]
    assert not FieldReport.objects.exists()


def test_a_menu_choice_leaves_an_unfinished_conversation(agent, phone):
    phone.write("/report")
    phone.press("Rain")
    assert phone.write("Change language") == ["Which language should I use?"]
    assert phone.press("አማርኛ")[1] == say("menu", "am")
    agent.refresh_from_db()
    assert (agent.language, agent.state) == ("am", {})


# --- Registering farmers ---------------------------------------------------------------


def register(phone: Phone, number="0911 234567") -> list[str]:
    phone.write("/register")
    phone.press("Afaan Oromoo")
    phone.press("Yes")
    return phone.write(number)


def test_an_agent_registers_a_farmer_who_agrees(agent, phone):
    phone.write("Register a farmer")
    [question] = phone.press("Afaan Oromoo")
    assert "Ni walii galtuu?" in question  # the consent text, in the farmer's language
    phone.press("Yes")
    assert phone.write("0911 234567") == ["Which kebele?"]
    assert "deleteMessage" in phone.names()  # the number doesn't stay in the chat
    phone.write("Dire")
    phone.write("Chaltu")
    phone.press("Woman")
    assert phone.press("Yes")[0] == "Registered. The farmer gets the next message."
    farmer = Farmer.objects.get()
    assert (farmer.name, farmer.gender, farmer.is_youth) == ("Chaltu", "woman", True)
    assert (farmer.woreda, farmer.household.kebele.name_en) == (agent.woreda, "Dire")
    assert (farmer.consent.how, farmer.consent.text.language) == ("telegram", "om")


def test_the_number_is_never_kept_in_plain_sight(agent, phone):
    register(phone)
    agent.refresh_from_db()
    assert agent.state["step"] == 3
    assert "911234567" not in json.dumps(agent.state)


def test_nothing_is_kept_when_the_farmer_says_no(agent, phone):
    phone.write("/register")
    phone.press("Afaan Oromoo")
    assert phone.press("No")[0] == "All right. Nothing was saved."
    agent.refresh_from_db()
    assert agent.state == {}
    assert not Farmer.objects.exists()


def test_a_wrong_number_is_asked_again(agent, phone):
    answers = register(phone, "12345")
    assert "isn't an Ethiopian mobile number" in answers[0]
    assert "mobile number?" in answers[1]
    assert phone.write("0911234567") == ["Which kebele?"]


def test_a_number_on_the_list_is_not_added_twice(agent, phone):
    for expected in ("Registered.", "couldn't be registered"):
        register(phone)
        phone.write("Dire")
        for _ in range(2):
            phone.press("Skip")
        assert expected in phone.press("Skip")[0]
    assert Farmer.objects.count() == 1


# --- This week's messages --------------------------------------------------------------


@pytest.fixture
def sent(demo, officers, settings):
    settings.DEMO_MODE = True
    batch = make_weekly(demo, TODAY)
    workflow.approve_waiting(batch, officers.zone, Woreda.objects.for_farmers())
    batch.refresh_from_db()
    sending.send(batch, officers.zone)
    batch.refresh_from_db()
    return batch


def test_an_agent_sees_only_their_own_woreda(agent, sent, phone):
    answers = phone.write("/messages")
    assert len(answers) == 2  # one message and the menu
    assert "Boosat:" in answers[0]
    assert "ቦሰት፦" in answers[0]  # both languages, because this agent uses English
    assert "Forecast in mm: Mon 0, Tue 0" in answers[0]
    assert "EMI ten-day bulletin" in answers[0]
    assert "Test message for a demo" in answers[0]
    Agent.objects.update(language="om")
    [message, _] = phone.write("Ergaawwan torban kanaa")
    assert "ቦሰት፦" not in message
    assert "Wiixata 0, Kibxata 0" in message


def test_unchecked_or_unsent_messages_are_not_shown(agent, sent, phone, settings):
    settings.DEMO_MODE = False
    nothing = "There are no approved messages for Boset this week."
    assert phone.write("/messages")[0] == nothing
    MessageText.objects.update(
        status="reviewed", reviewed_by="A", reviewed_on=TODAY, approved_by="Office"
    )
    [message, _] = phone.write("/messages")
    assert "Boosat:" in message
    assert "Test message" not in message
    sent.status = "approved"
    sent.save()
    assert phone.write("/messages")[0] == nothing


def test_a_recording_comes_with_the_message(agent, sent, phone, signed_in):
    message = sent.messages.get(woreda=agent.woreda)
    page = f"/messages/{message.pk}/voice/"
    assert "Akkam jirtu" in signed_in.get(page).content.decode()
    wrong = SimpleUploadedFile("note.exe", b"x")
    assert b"Use an MP3" in signed_in.post(page, {"language": "om", "file": wrong}).content
    for _ in range(2):  # a second recording replaces the first
        file = SimpleUploadedFile("note.mp3", b"sound")
        signed_in.post(page, {"language": "om", "file": file})
    assert VoiceNote.objects.count() == 1
    phone.write("/messages")
    assert phone.names().count("sendAudio") == 1


def test_agents_are_told_when_messages_go_out(agent, sent, monkeypatch, settings):
    lume = Woreda.objects.get(name_en="Lume")
    Agent.objects.create(name="B", woreda=lume, telegram_id=777)
    Agent.objects.create(name="C", woreda=lume, telegram_id=888, is_active=False)
    Agent.objects.create(name="D", woreda=lume)
    assert tasks.tell_agents(sent.pk) == 0  # no token, so nothing happens

    server = FakeServer(blocked={777})
    monkeypatch.setattr(tasks, "make_request", lambda: server)
    settings.TELEGRAM_BOT_TOKEN = "1:made-up"
    assert tasks.tell_agents(sent.pk) == 1  # the one who blocked the bot stops nobody else
    chats = [data["chat_id"] for name, data in server.calls if name == "sendMessage"]
    assert sorted(chats) == [555, 777]


# --- The texts -------------------------------------------------------------------------


def test_every_text_exists_in_every_language():
    for key, row in all_texts().items():
        blanks = {part.split("}")[0] for part in row["en"].split("{")[1:]}
        for language in ("en", *LANGUAGES):
            assert row[language], (key, language)
            assert all(f"{{{name}}}" in row[language] for name in blanks), (key, language)
    for language in ("en", *LANGUAGES):
        menu = [say(key, language) for key in all_texts() if key.startswith("menu_")]
        assert len(set(menu)) == 4  # the menu is recognised by its words


def test_the_bot_needs_a_token(db):
    with pytest.raises(CommandError, match="@BotFather"):
        call_command("run_bot")


def test_the_token_stays_out_of_the_logs(settings):
    assert settings.LOGGING["loggers"]["httpx"]["level"] == "WARNING"


# --- Officers' pages -------------------------------------------------------------------


def test_an_officer_adds_an_agent_and_sees_the_code_once(boset, signed_in, settings):
    settings.TELEGRAM_BOT_USERNAME = "agromet_bot"
    response = signed_in.post("/agents/", {"name": "Dawit", "woreda": boset.pk})
    agent = Agent.objects.get()
    page = response.content.decode()
    assert agent.code in page
    assert f"https://t.me/agromet_bot?start={agent.code}" in page
    assert response["Cache-Control"] == "no-store"
    assert agent.code not in signed_in.get("/agents/").content.decode()
    old = agent.code
    signed_in.post(f"/agents/{agent.pk}/code/")
    agent.refresh_from_db()
    assert agent.code != old
    signed_in.post(f"/agents/{agent.pk}/switch/")
    agent.refresh_from_db()
    assert (agent.is_active, agent.code) == (False, None)


def test_officers_only_reach_their_own_woreda(agent, boset, signed_in):
    lume = Woreda.objects.get(name_en="Lume")
    other = Agent.objects.create(name="Other", woreda=lume)
    report = FieldReport.objects.create(agent=other, woreda=lume, kind="rain", rain="good")
    report.photo.save("x.jpg", SimpleUploadedFile("x.jpg", PHOTO))
    assert signed_in.post(f"/agents/{other.pk}/switch/").status_code == 404
    assert signed_in.get(f"/reports/{report.pk}/").status_code == 404
    assert signed_in.get(f"/reports/{report.pk}/photo/").status_code == 404
    assert "Lume" not in signed_in.get("/reports/").content.decode()
    assert "Lume" not in signed_in.get("/reports/field-reports.csv").content.decode()
    form = {"name": "X", "woreda": lume.pk}
    assert signed_in.post("/agents/", form).status_code == 200
    assert Agent.objects.count() == 2


def test_a_report_is_checked_or_passed_on(agent, signed_in, officers):
    report = FieldReport.objects.create(agent=agent, woreda=agent.woreda, kind="pest", place="Dire")
    page = signed_in.get(f"/reports/{report.pk}/").content.decode()
    assert "Only a plant protection expert can say what this is" in page
    address = f"/reports/{report.pk}/"
    assert b"required" in signed_in.post(address, {"step": "pass_on", "passed_to": ""}).content
    signed_in.post(address, {"step": "pass_on", "passed_to": "Zone plant protection"})
    report.refresh_from_db()
    assert (report.status, report.handled_by) == ("passed_on", officers.boset)
    signed_in.post(address, {"step": "checked"})
    report.refresh_from_db()
    assert report.status == "checked"
    log = Entry.objects.filter(action="report.passed_on").get()
    assert "to Zone plant protection" in log.summary


def test_reports_download_as_a_safe_spreadsheet(agent, signed_in):
    FieldReport.objects.create(
        agent=agent, woreda=agent.woreda, kind="rain", rain="none", note="=1+1"
    )
    content = signed_in.get("/reports/field-reports.csv").content.decode("utf-8-sig")
    [row] = csv.DictReader(io.StringIO(content))
    assert (row["what"], row["note"], row["woreda"]) == ("No rain", "'=1+1", "Boset")


def test_reports_can_be_filtered(agent, signed_in):
    FieldReport.objects.create(agent=agent, woreda=agent.woreda, kind="rain", rain="none")
    FieldReport.objects.create(agent=agent, woreda=agent.woreda, kind="pest")
    page = signed_in.get("/reports/?kind=pest").content.decode()
    assert "possible pest" in page
    assert "No rain" not in page
