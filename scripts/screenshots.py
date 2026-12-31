"""Take a picture of every page of the demo for docs/screenshots.

Needs Playwright (backend/requirements-browser.txt) and a running demo:
  DEMO_PASSWORD=... python scripts/screenshots.py
"""

import os
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

SITE = os.environ.get("DEMO_SITE", "http://localhost:8000")
FOLDER = Path(__file__).resolve().parent.parent / "docs" / "screenshots"
PAGES = [
    ("week", "/", "This week's messages, with the heavy rain alert on top"),
    ("weather", "/weather/", "Rain in the last 30 days compared with normal"),
    ("warning", "/warnings/new/", "Passing on an official warning"),
    ("farmers", "/farmers/", "Farmers, with masked numbers"),
    ("register", "/farmers/new/", "Registering a farmer who agrees"),
    ("import", "/farmers/import/", "Adding a list of farmers"),
    ("reports", "/reports/", "Field reports from development agents"),
    ("agents", "/agents/", "Development agents on Telegram"),
    ("replies", "/replies/", "Replies from farmers"),
    ("reach", "/reach/", "Who the weekly message reached"),
    ("summary", "/reach/summary/", "One page to print for officials"),
    ("history", "/batches/", "Earlier messages"),
    ("log", "/log/", "Who did what"),
]


def main() -> None:
    taken = []

    def take(page: Page, name: str, words: str) -> None:
        file = f"{name}.jpg"
        page.wait_for_load_state("networkidle")  # photos come after the page
        page.screenshot(path=FOLDER / file, type="jpeg", quality=72, full_page=True)
        taken.append((file, words))

    with sync_playwright() as run:
        browser = run.chromium.launch(executable_path=os.environ.get("TEST_BROWSER") or None)
        page = browser.new_page(viewport={"width": 1100, "height": 720})
        page.goto(f"{SITE}/login/")
        take(page, "login", "Signing in")
        page.fill("#id_username", "zone")
        page.fill("#id_password", os.environ["DEMO_PASSWORD"])
        page.get_by_role("button", name="Sign in").click()
        page.locator("li.message").first.wait_for()
        for name, address, words in PAGES:
            page.goto(SITE + address)
            take(page, name, words)

        page.goto(f"{SITE}/reports/?kind=pest")
        page.locator("td.when a").first.click()
        take(page, "pest", "A pest report. The service never says what it is")
        page.goto(f"{SITE}/farmers/")
        page.locator("tbody a").first.click()
        take(page, "farmer", "What we keep about a farmer, and their rights")

        page.goto(SITE)
        week = page.locator("section.weekly")
        week.get_by_role("link", name="Edit").first.click()
        take(page, "edit", "Changing the words, with the length counted while typing")
        page.goto(SITE)
        week.get_by_role("button", name="Approve all").click()
        page.get_by_role("link", name="Go to sending").click()
        take(page, "send", "What sending would do")
        page.locator("[name=sure]").check()
        page.get_by_role("button", name="Send to").click()
        page.get_by_role("link", name="Radio and call scripts").click()
        take(page, "scripts", "Texts to read out on the radio or record for calls")

        state = page.context.storage_state()
        phone = browser.new_page(viewport={"width": 390, "height": 844}, storage_state=state)
        phone.goto(f"{SITE}/weather/", wait_until="networkidle")
        phone.screenshot(path=FOLDER / "phone.jpg", type="jpeg", quality=72)
        taken.append(("phone.jpg", "The weather page on a phone"))
        browser.close()

    lines = [
        "# Every page of the demo",
        "",
        "Made-up farmers and weather, set on 22 June 2026. Taken with `scripts/screenshots.py`.",
    ]
    for file, words in taken:
        lines += ["", f"## {words}", "", f"![{words}]({file})"]
    (FOLDER / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(taken)} pictures in {FOLDER}")


if __name__ == "__main__":
    main()
