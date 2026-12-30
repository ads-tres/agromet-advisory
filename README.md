# AgroMet Advisory

Local, actionable weather advice for Ethiopian smallholder farmers. The service turns Ethiopian Meteorological Institute (EMI) forecasts into short messages for each woreda, in Amharic and Afaan Oromo, delivered by SMS, voice call, a Telegram bot for development agents, and community radio. A woreda or regional officer approves each week's messages, and farmer replies flow back to a dashboard.

It is built as a last-mile delivery tool for existing government programs, not a replacement for them.

**Status:** early development. Goal: a working demo for one zone by January 31, 2027.

## Stack

Django 5.2 (LTS) with GeoDjango · PostgreSQL with PostGIS · Django Ninja API · Celery and Redis · Docker Compose

## Run it with Docker

```bash
cp .env.example .env          # then set DJANGO_SECRET_KEY
docker compose up --build
docker compose exec web python manage.py migrate
docker compose exec web python manage.py createsuperuser
```

- Admin: http://localhost:8000/admin/
- API docs: http://localhost:8000/api/docs
- Health check: http://localhost:8000/api/health

## Run it without Docker

You need Python 3.12+, PostgreSQL 16 with PostGIS 3, GDAL and Redis.

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp ../.env.example ../.env    # change the "db" and "redis" hosts to localhost
python manage.py migrate
python manage.py runserver
celery -A config worker -l info   # in a second terminal
```

## Tests and lint

```bash
cd backend
pytest
ruff check . && ruff format --check .
```

GitHub Actions runs the same checks on every push and pull request.

## Project layout

```
backend/
  config/        settings, URLs, Celery
  api/           JSON API (Django Ninja)
  geo/           regions, zones, woredas, kebeles
  climate/       rainfall history and forecasts per woreda
  advisories/    rule engine, message templates, officer approval
  farmers/       registration and consent
  messaging/     SMS and voice delivery, replies
  telegram_bot/  bot for development agents
  tests/
data/            scripts that fetch and prepare data (no large files in Git)
docs/            architecture, data agreements, pitch material
```

## Data sources

| Source | Use |
|---|---|
| EMI forecasts and agromet bulletins | Official message content (production) |
| CHIRPS and ENACTS rainfall | Rainfall history and "normal" per woreda |
| Open-Meteo | Demo forecasts only (free tier is non-commercial) |
| FEWS NET admin 3 boundaries | Woreda boundaries |
| Regional crop calendars | Planting and harvest windows |

## Data protection

Farmer data falls under Ethiopia's Personal Data Protection Proclamation No. 1321/2024. Production must be hosted in Ethiopia, collect only what messages need, and record consent.
