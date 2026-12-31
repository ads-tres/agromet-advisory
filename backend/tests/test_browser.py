"""One walk through a real browser. Skipped where Playwright or its browser isn't installed.

To run it: pip install -r requirements-browser.txt && playwright install chromium
"""

import os

import pytest
from django.db import connections

from advisories.batches import make_weekly
from advisories.models import Batch
from config.clock import today

playwright = pytest.importorskip("playwright.sync_api")


@pytest.fixture
def page(monkeypatch):
    # Playwright runs its own event loop, which Django would otherwise refuse to work beside.
    monkeypatch.setenv("DJANGO_ALLOW_ASYNC_UNSAFE", "true")
    with playwright.sync_playwright() as run:
        try:
            browser = run.chromium.launch(executable_path=os.environ.get("TEST_BROWSER") or None)
        except playwright.Error as error:
            pytest.skip(f"No browser: {str(error).splitlines()[0]}")
        page = browser.new_page()
        page.problems = []
        page.on("pageerror", lambda error: page.problems.append(str(error)))
        yield page
        browser.close()
        connections.close_all()  # the ones opened beside Playwright's event loop


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_a_zone_officer_checks_and_sends_a_week(live_server, page, demo, officers, settings):
    settings.DEMO_MODE = True
    batch = make_weekly(demo, today())

    page.goto(f"{live_server.url}/")
    page.fill("#id_username", "zone")
    page.fill("#id_password", "a-long-password")
    page.get_by_role("button", name="Sign in").click()

    row = page.locator("li.message", has_text="Boset")
    row.get_by_role("link", name="Edit").click()
    page.fill("#id_om", "Boosat: " + "a" * 160)
    page.locator("#length-om .over").wait_for()  # the counter follows the typing
    page.fill("#id_om", "Boosat: Bishaan qusadhaa.")
    page.get_by_role("button", name="Save").click()

    page.locator("li.message", has_text="Boset").get_by_role("button", name="Approve").click()
    page.get_by_text("9 waiting, 1 approved, 0 rejected").wait_for()
    page.get_by_role("button", name="Approve the other 9").click()
    page.get_by_role("link", name="Go to sending").click()
    page.locator("[name=sure]").check()
    page.get_by_role("button", name="Send to").click()
    page.get_by_text("Sent 10 messages").wait_for()

    assert page.problems == []
    assert Batch.objects.get(pk=batch.pk).is_sent
