# Things only a person can do

Claude Code never waits for these. It builds with sample data or a fake service and carries on. The demo becomes real as these get done.

Claude Code: add an item when you find something new. Don't remove items; tick them.

## For the demo

- [ ] **Confirm the demo zone** (by January 5). The plan uses East Shewa, Oromia. To change it, set `DEMO_ZONE` in `.env`. Everything local depends on it.
- [ ] **Open an AfroMessage account** (apply by January 5). Ask for an API token, a sender name and the price per SMS in birr. They go in `.env` as `AFROMESSAGE_API_TOKEN`, `AFROMESSAGE_SENDER` and `SMS_PRICE_BIRR`. You need this to show a real SMS arriving in the meeting, and approval may take time. Then set `SMS_BACKEND=afromessage`, add your own number to `SMS_ALLOWED_NUMBERS`, and run `python manage.py send_test_sms 09...` with it. Also ask how farmers' replies reach us, since that may need a short code. Our address for them is `/sms/incoming/<SMS_WEBHOOK_SECRET>/`.
- [ ] **Create a Telegram bot** with @BotFather (by January 10). The token and the bot's name go in `.env` as `TELEGRAM_BOT_TOKEN` and `TELEGRAM_BOT_USERNAME`. Remove the # in front of `COMPOSE_PROFILES` there, so the bot starts with everything else. Then add yourself under Field reports, Development agents, and link your phone with the code.
- [ ] **Have the messages checked** (by January 18) by a fluent Amharic speaker and a fluent Afaan Oromo speaker, ideally from the zone. The drafts are in [translations.md](translations.md), with a column for corrections. Claude's drafts will contain mistakes, so they can't go to real people until this is done.
- [ ] **Get the zone's crop calendar** (by January 18) from the zone or regional agriculture office, with the name of the person who approves it. Until then, planting and harvest dates are only a sample.
- [ ] **Get the eight actions approved** (by January 18) by the same office. They come from EMI's bulletins, for example "clean and repair the drainage channels" before heavy rain. They're in the admin under Advisories, Message texts, kind Action. Fill in who approved each one.
- [ ] **Talk to ATI and Precision Development (PxD)** (by January 20), before the pitch. They're part of a programme with MoA and EMI that plans weather messages for [1 to 3 million farmers by 2027](https://www.povertyactionlab.org/initiative-project/scaling-agro-met-advisories-ethiopia). Officials will ask how this fits. Find out whether approval by woreda officers and reports from agents would help them. They could be your best partner.
- [ ] **Rehearse** (by January 25) with `docs/DEMO.md`, in front of someone who hasn't seen it, with the internet off.
- [ ] **List the phone numbers for the demo** (before the meeting) in `.env` as `SMS_ALLOWED_NUMBERS`: yours, and those of the officials you'll meet, if they agree. No other number can receive a real SMS.
- [ ] **Choose a licence, or make the repo private** (before the pitch). The code is public, but without a licence nobody is allowed to reuse it. Apache 2.0 suits a tool you want government to adopt.

- [ ] **Load the real woreda boundaries** on a computer with normal internet. The cloud workspace that built step 2 couldn't reach the sites, so the app uses made-up shapes, marked as a sample. Run `python data/fetch_boundaries.py`, then the `load_boundaries` command it prints, then `python manage.py set_demo_zone`. Check that about ten rural woredas are listed.

- [ ] **Load the real weather**, on the same computer, after the boundaries: `python manage.py load_rainfall_normals`, `python manage.py load_rainfall`, `python manage.py fetch_forecast`, then `python manage.py weather_summary`. The first one reads 1,080 small pieces of map and can be stopped and started. If CHIRPS or Open-Meteo has changed something, the error says what couldn't be found.

## Before any real farmer is registered

- [ ] A server in Ethiopia
- [ ] Registration with the Ethiopian Communications Authority as a data controller, and a lawyer's check of the consent wording. It's shown when you register a farmer, and it's in the admin under Farmers, Consent texts
- [ ] If a ministry system should read the totals, a `REACH_API_KEY` that you give only to them
- [ ] A long random `PHONE_KEY` on the server, with a copy in a safe place. Without it the phone numbers can't be read again
- [ ] An agreement with EMI for its forecasts, and its approval of the rule settings (in the admin under Advisories, Rule settings): heavy rain, start of the rains, dry spells, and what counts as likely. A guide on EMI's own website uses a stricter start of the rains: 20 mm in 3 days, then no 8 dry days in a row in the next 30. Ask which one they prefer; it's a setting
- [ ] An agreement with the regional agriculture bureau for the pilot

## Only if Claude Code runs in the cloud

Cloud sessions block most websites. Allow these in the environment's network settings, or run Claude Code on your computer, where they aren't blocked:

- `data.chc.ucsb.edu` for rainfall
- `api.open-meteo.com` for the demo forecast
- `data.humdata.org` and `fews.net` for woreda boundaries. If the download moves to another address, the error message names it; allow that one too.
