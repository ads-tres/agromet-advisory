# Farmer Climate Advisory Service

Turns official Ethiopian Meteorological Institute (EMI) forecasts into short, local, actionable messages for smallholder farmers, per woreda, in Amharic and Afaan Oromo (Tigrinya later). Messages go out by SMS, recorded voice calls, a Telegram bot for development agents (DAs), and community radio scripts. A woreda or regional officer approves each week's messages before they are sent, and farmer replies and DA field reports flow back to the dashboard.

The project is positioned as a last-mile delivery tool for existing government programs (MoA's Digital Agriculture Roadmap 2025 to 2032, EMI, ATI, EIAR), not a competing service.

## Goal right now

A working demo for one zone (East Shewa, Oromia, unless `DEMO_ZONE` says otherwise) by January 31, 2027, to pitch a pilot for the 2027 Kiremt season.

## Stack

- Python 3.12+, Django 5 with GeoDjango, Django Ninja for the JSON API
- PostgreSQL with PostGIS
- Celery with Redis for scheduled data pulls and weekly sends
- Django templates with HTMX for the officer dashboard (must work on slow connections)
- GeoDjango's own GDAL support for rainfall maps (no xarray or geopandas unless a step really needs them), httpx for web requests
- python-telegram-bot for the DA bot
- SMS through AfroMessage (local gateway); voice calls added in the pilot
- Docker Compose for local development and deployment
- pytest and pytest-django for tests

## How to work

The full plan is in `docs/PLAN.md`: the steps in order, the decisions already made, and the working loop. Follow it in every session.

- The next piece of work is the first unticked task in the plan. Tick it in the same commit that finishes it.
- Run `check.py` in `backend/` before every commit. Commit only when it prints `ALL CHECKS PASSED`.
- One branch and one pull request per step. Go on to the next step without waiting for the merge, and never merge.
- Don't stop to ask. Use the plan's decisions; if something isn't covered, take the simplest option that's easy to undo and record it there.
- Anything only a person can do goes in `docs/HUMAN-TODO.md`. Build against sample data or a fake, and carry on.

## Rules

- **Commits:** commit only as the configured git user. Never add Co-Authored-By, Claude-Session, "Generated with Claude Code" or any other AI attribution to commit messages or PR descriptions.
- **Official source:** credit EMI only when the forecast came from EMI. Never present any other forecast as official. Open-Meteo is for the demo only (its free tier is non-commercial), and messages built on it say they are a demo.
- **Rainfall data:** CHIRPS v3 only. Production of v2 ends after December 2026.
- **No own agronomy:** crop, fertilizer and pesticide advice comes only from regional bureaus, MoA or EIAR (for example HaFAS). The system fills in weather and timing; it never invents rates or product names.
- **Pest and hail alerts:** relay official alerts only; never predict or diagnose.
- **Data protection (Proclamation 1321/2024):** host in Ethiopia; collect only phone, name, language, kebele and consent, plus optional gender and youth for the reach page; encrypt phone numbers; record consent with a timestamp; make deletion and export possible.
- **Low bandwidth and basic phones:** no farmer-facing app. Keep dashboard pages light.
- **Real messages:** nothing real is sent unless the number is in `SMS_ALLOWED_NUMBERS`. The default only writes to the log. Draft translations never go to real people.
- **Messages:** one SMS in Afaan Oromo (160 characters), up to two in Amharic (134), or a 30-second call; name the area, the days and one action; plain words for confidence ("likely"), no percentages.
- **Secrets:** API keys only in environment variables, never in the repo.
- **Tests:** always for the rule engine, permissions, consent and anything that sends messages.
