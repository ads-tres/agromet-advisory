"""The demo: one command, no internet, safe to repeat, and a rehearsal that works."""

import re
import socket
from datetime import date
from io import StringIO

import pytest
from django.conf import settings as project
from django.core.management import CommandError, call_command
from django.db import connection
from django.test import Client

from advisories.models import Batch
from dashboard.checks import no_demo_settings
from dashboard.models import Officer
from farmers.models import Farmer
from messaging.models import InboundMessage, OutboundMessage
from telegram_bot.models import Agent, FieldReport


@pytest.fixture
def demo_settings(settings, tmp_path):
    settings.DEMO_MODE = True
    settings.DEMO_DATE = date(2026, 6, 22)
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def no_internet(monkeypatch):
    """Any attempt to reach another computer fails, as in a meeting room without a connection."""
    connect = socket.socket.connect
    here = {"localhost", "127.0.0.1", "::1", connection.settings_dict["HOST"]}

    def only_here(self, address):
        if isinstance(address, tuple) and address[0] not in here:
            raise AssertionError(f"Tried to reach {address[0]}")
        return connect(self, address)

    monkeypatch.setattr(socket.socket, "connect", only_here)


def setup(**options) -> str:
    out = StringIO()
    call_command("setup_demo", stdout=out, **options)
    return out.getvalue()


def test_one_command_makes_the_whole_demo_without_internet(db, demo_settings, no_internet):
    said = setup()
    passwords = dict(re.findall(r"^  (zone|boset|admin) +(\S+) +\w+", said, re.MULTILINE))
    assert len(passwords) == 3
    client = Client()
    for name, password in passwords.items():
        assert client.post("/login/", {"username": name, "password": password}).status_code == 302
        assert "Messages for the week" in client.get("/").content.decode()
    for page, words in {
        "/weather/": "Much below normal",
        "/farmers/": "300 farmers",
        "/reports/": "possible pest or disease, with a photo",
        "/agents/": "Dawit (demo)",
        "/replies/": "Roobni ganda keenyatti hin dhufne.",
        "/reach/summary/": "These are not real results.",
    }.items():
        assert words in client.get(page).content.decode(), page
    report = FieldReport.objects.get(kind="pest")
    photo = client.get(f"/reports/{report.pk}/photo/")
    assert b"".join(photo.streaming_content).startswith(b"\xff\xd8")


def test_running_it_again_changes_nothing(db, demo_settings):
    setup()
    models = [Batch, Farmer, OutboundMessage, InboundMessage, Agent, FieldReport, Officer]
    before = [model.objects.count() for model in models]
    said = setup()
    assert [model.objects.count() for model in models] == before
    assert said.count("the password you already have") == 3
    assert "Write the passwords down" in setup(new_passwords=True)


def test_starting_over_brings_this_week_back(db, demo_settings, officers):
    setup()
    week = Batch.objects.get(kind="weekly", day="2026-06-22")
    past = Batch.objects.exclude(day="2026-06-22").count()
    week.messages.update(status="approved")
    Batch.objects.filter(pk=week.pk).update(status="sent")
    setup(start_over=True)
    again = Batch.objects.get(kind="weekly", day="2026-06-22")
    assert (again.status, again.messages.filter(status="waiting").count()) == ("draft", 10)
    assert Batch.objects.exclude(day="2026-06-22").count() == past


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
@pytest.mark.parametrize(
    ("day", "host", "https"),
    [(date(2026, 6, 22), "localhost", False), (date(2026, 6, 25), ".example.et", True)],
    ids=["Monday here", "Thursday on a server"],
)
def test_the_rehearsal_walks_through_everything(
    day, host, https, demo_settings, settings, no_internet, caplog
):
    settings.DEMO_DATE = day
    settings.ALLOWED_HOSTS, settings.SECURE_SSL_REDIRECT = [host], https
    setup()
    out = StringIO()
    with caplog.at_level("INFO", logger="agromet.sms"):
        call_command("rehearse_demo", stdout=out)
    assert "300 SMS sent, to the log only" in out.getvalue()
    assert "The demo works." in out.getvalue()
    assert sum("only written here" in line for line in caplog.messages) == 300
    assert Batch.objects.get(kind="weekly", day=day).status == "draft"


@pytest.mark.parametrize("command", ["setup_demo", "rehearse_demo"])
def test_nothing_happens_outside_demo_mode(db, command):
    with pytest.raises(CommandError, match="DEMO_MODE"):
        call_command(command)


def test_no_rehearsal_with_real_sms(db, demo_settings, settings):
    settings.SMS_BACKEND = "afromessage"
    with pytest.raises(CommandError, match="sends real messages"):
        call_command("rehearse_demo")


def test_a_real_server_is_warned_about_demo_settings(demo_settings, settings):
    assert [w.id for w in no_demo_settings(None)] == ["demo.W001", "demo.W002", "demo.W003"]
    settings.DEMO_MODE, settings.DEMO_DATE, settings.FORECAST_SOURCE = False, None, "emi"
    assert no_demo_settings(None) == []


README = project.BASE_DIR.parent / "README.md"


@pytest.mark.skipif(not README.exists(), reason="The README isn't inside the Docker container")
def test_every_command_in_the_readme_exists():
    from django.core.management import get_commands

    used = set(re.findall(r"manage\.py (\w+)", README.read_text()))
    assert used >= {"setup_demo", "rehearse_demo"}
    assert used <= set(get_commands())
