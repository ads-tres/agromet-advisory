# AgroMet Advisory

Local, actionable weather advice for Ethiopian smallholder farmers. The service turns Ethiopian Meteorological Institute (EMI) forecasts into short messages for each woreda, in Amharic and Afaan Oromo, delivered by SMS, voice call, a Telegram bot for development agents, and community radio. A woreda or regional officer approves each week's messages, and farmer replies flow back to a dashboard.

It is built as a last-mile delivery tool for existing government programs, not a replacement for them.

**Status:** the demo for one zone works, with made-up farmers and weather. No real farmer uses it yet. The goal is a pilot in the Kiremt season of 2027. What's built and what's next is in the [build plan](docs/PLAN.md), and what only a person can do is in [HUMAN-TODO](docs/HUMAN-TODO.md).

## Stack

Django 5.2 (LTS) with GeoDjango · PostgreSQL with PostGIS · Django Ninja API · Celery and Redis · Docker Compose

## See the demo

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/), or Docker with Compose on Linux.

```bash
git clone https://github.com/ads-tres/agromet-advisory.git
cd agromet-advisory
cp .env.example .env
docker compose up --build
```

The first start takes a while and prepares the database. When it's running, open a second terminal in the same folder:

```bash
docker compose exec web python manage.py setup_demo
```

It prints three user names with passwords. Open http://localhost:8000/ and sign in as `zone`. You'll see the messages for ten woredas in East Shewa, as if it were 22 June 2026, when the main rains begin.

- Approve the messages, then choose "Go to sending". Nothing leaves your computer: the messages are only written to the log.
- What to show and say in a meeting is in [docs/DEMO.md](docs/DEMO.md), and pictures of every page are in [docs/screenshots](docs/screenshots/README.md).
- `docker compose exec web python manage.py rehearse_demo` walks through everything once and puts it back.
- `docker compose exec web python manage.py setup_demo --start-over` takes back this week's messages, so you can show it again.

The admin is at http://localhost:8000/admin/ and the API at http://localhost:8000/api/docs. Totals for ministry systems are at `/api/reach`, with a key from `REACH_API_KEY`. The Telegram bot starts only with a token: see `.env.example`.

## Run it without Docker

On Ubuntu 24.04, one script installs PostGIS, GDAL, Redis and the Python packages, and creates `.env` and the database:

```bash
bash scripts/setup-ubuntu.sh
cd backend && source .venv/bin/activate
python manage.py setup_demo
python manage.py runserver
celery -A config worker -l info   # in a second terminal
```

On another system, install Python 3.12+, PostgreSQL 16 with PostGIS 3, GDAL and Redis yourself, and use `localhost` in `.env` in place of `db` and `redis`.

## Real data

Use a second copy of the project, on a computer with normal internet. Each copy has its own database, so the demo stays as it is.

```bash
git clone https://github.com/ads-tres/agromet-advisory.git agromet-real
cd agromet-real
cp .env.example .env
```

In its `.env`, set `FORECAST_SOURCE=open-meteo` and `WEB_PORT=8001`, and leave `DEMO_DATE` empty. Start it with `docker compose up --build`. Then run these in order, each with `docker compose exec web` in front. They can all be stopped and run again.

```bash
python /data/fetch_boundaries.py         # then run the load_boundaries command it prints
python manage.py set_demo_zone
python manage.py load_rainfall_normals   # usual rain, 1991 to 2020
python manage.py load_rainfall           # daily rain, last 400 days
python manage.py fetch_forecast          # Open-Meteo, for the demo only
python manage.py setup_demo              # officers, made-up farmers and this week's messages
```

Open http://127.0.0.1:8001/ (with `localhost`, signing in here would sign you out of the demo). From then on the forecast is fetched every morning at 05:30, and rainfall every Sunday. After some weeks, `python manage.py forecast_check` shows how often the forecasts were right.

To add an officer, open the admin, add a user, and then add an officer with that user's role and place.

## Checks

One command runs lint, formatting, the settings check, the migration check and the tests:

```bash
docker compose run --rm web python check.py    # with Docker
cd backend && python check.py                  # without Docker
```

GitHub Actions runs the same command on every pull request.

## Project layout

```
backend/
  config/        settings, URLs, Celery
  api/           JSON API (Django Ninja)
  geo/           regions, zones, woredas, kebeles, map drawing
  climate/       rainfall history and forecasts per woreda
  advisories/    rule engine, message texts, batches, approval and sending
  dashboard/     officers' pages and roles
  audit/         the log of who did what
  farmers/       registration and consent
  messaging/     SMS sending, delivery reports, farmers' replies
  telegram_bot/  bot for development agents
  tests/
data/            scripts that fetch and prepare data (no large files in Git)
scripts/         machine setup
docs/            build plan, open tasks for people, architecture, pitch material
```

## Data sources

| Source | Use |
|---|---|
| EMI forecasts and agromet bulletins | Official message content (production) |
| CHIRPS v3 rainfall (CC BY 4.0) | Rainfall history and "normal" per woreda |
| Open-Meteo | Demo forecasts only (free tier is non-commercial) |
| OCHA COD-AB for Ethiopia, reviewed December 2024 | Woreda boundaries |
| Regional crop calendars | Planting and harvest windows |

## Data protection

Farmer data falls under Ethiopia's Personal Data Protection Proclamation No. 1321/2024. Production must be hosted in Ethiopia, collect only what messages need, and record consent.

- Phone numbers are encrypted with `PHONE_KEY`. Officers see only the last three digits, and logs and error pages hide them.
- A farmer can't be saved without consent, and each consent keeps the exact words, the time and who wrote it down.
- An officer can stop the messages, download everything about a farmer, or delete it. Deleting leaves only a count.
