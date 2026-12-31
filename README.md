# AgroMet Advisory

Local, actionable weather advice for Ethiopian smallholder farmers. The service turns Ethiopian Meteorological Institute (EMI) forecasts into short messages for each woreda, in Amharic and Afaan Oromo, delivered by SMS, voice call, a Telegram bot for development agents, and community radio. A woreda or regional officer approves each week's messages, and farmer replies flow back to a dashboard.

It is built as a last-mile delivery tool for existing government programs, not a replacement for them.

**Status:** early development. Goal: a working demo for one zone by January 31, 2027. The steps are in the [build plan](docs/PLAN.md), and what only a person can do is in [HUMAN-TODO](docs/HUMAN-TODO.md).

## Stack

Django 5.2 (LTS) with GeoDjango · PostgreSQL with PostGIS · Django Ninja API · Celery and Redis · Docker Compose

## Run it with Docker

```bash
cp .env.example .env
docker compose up --build
```

The first start prepares the database. Then, in a second terminal:

```bash
docker compose exec web python manage.py createsuperuser
docker compose exec web python manage.py load_boundaries --sample
docker compose exec web python manage.py set_demo_zone
docker compose exec web python manage.py load_sample_weather
docker compose exec web python manage.py load_sample_calendar
docker compose exec web python manage.py load_message_texts
docker compose exec web python manage.py seed_demo_farmers
docker compose exec web python manage.py fetch_forecast --source sample
docker compose exec web python manage.py make_messages
```

The sample shapes and weather are made up. The commands for the real data are under "Real data" below.

- Officers' pages: http://localhost:8000/
- Admin: http://localhost:8000/admin/
- API docs: http://localhost:8000/api/docs. Totals for ministry systems are at `/api/reach`, with a key from `REACH_API_KEY`
- Health check: http://localhost:8000/api/health

## Run it without Docker

On Ubuntu 24.04, one script installs PostGIS, GDAL, Redis and the Python packages, and creates `.env` and the database:

```bash
bash scripts/setup-ubuntu.sh
cd backend && source .venv/bin/activate
python manage.py runserver
celery -A config worker -l info   # in a second terminal
```

On another system, install Python 3.12+, PostgreSQL 16 with PostGIS 3, GDAL and Redis yourself, and use `localhost` in `.env` in place of `db` and `redis`.

The Telegram bot starts only with a token: see `.env.example`.

To add an officer, open the admin, add a user, and then add an officer with that user's role and place.

## Real data

These need normal internet. Run each with `docker compose exec web` in front. All of them can be stopped and run again.

```bash
python /data/fetch_boundaries.py         # then run the load_boundaries command it prints
python manage.py set_demo_zone
python manage.py load_rainfall_normals   # usual rain, 1991 to 2020
python manage.py load_rainfall           # daily rain, last 400 days
python manage.py fetch_forecast          # Open-Meteo, for the demo only
python manage.py forecast_check          # how often past forecasts were right
```

The forecast is then fetched every morning at 05:30, and rainfall every Sunday.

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
