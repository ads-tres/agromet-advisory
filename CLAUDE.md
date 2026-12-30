# Farmer Climate Advisory Service

Turns official Ethiopian Meteorological Institute (EMI) forecasts into short, local, actionable messages for smallholder farmers, per woreda, in Amharic and Afaan Oromo (Tigrinya later). Messages go out by SMS, recorded voice calls, a Telegram bot for development agents (DAs), and community radio scripts. A woreda or regional officer approves each week's messages before they are sent, and farmer replies and DA field reports flow back to the dashboard.

The project is positioned as a last-mile delivery tool for existing government programs (MoA's Digital Agriculture Roadmap 2025 to 2032, EMI, ATI, EIAR), not a competing service.

## Goal right now

A working demo for one zone (about 10 woredas, in Amhara or Oromia) by January 31, 2027, to pitch a pilot for the 2027 Kiremt season.

## Stack

- Python 3.12+, Django 5 with GeoDjango, Django Ninja for the JSON API
- PostgreSQL with PostGIS
- Celery with Redis for scheduled data pulls and weekly sends
- Django templates with HTMX for the officer dashboard (must work on slow connections)
- xarray, rioxarray, geopandas for rainfall and forecast processing
- python-telegram-bot for the DA bot
- SMS through AfroMessage (local gateway); voice calls added in the pilot
- Docker Compose for local development and deployment
- pytest and pytest-django for tests

## Build order for the demo

1. Project setup: Django project, PostGIS, Celery, Docker Compose, settings from environment variables
2. Geography: load woreda boundaries (FEWS NET admin 3) and the demo zone's woredas
3. Rainfall: CHIRPS history per woreda; daily forecast per woreda (Open-Meteo for the demo only)
4. Rule engine: forecast + crop calendar into message products (weekly outlook, rain onset and planting window, dry-spell warning, heavy rain and hail alert, harvest window)
5. Templates in Amharic and Afaan Oromo, filled with woreda, days and one action
6. Officer dashboard: preview, edit, approve, send; audit log of who approved what
7. Farmer registration: phone, language, kebele, consent; second household number for women
8. SMS sending and delivery reports; farmer replies (1 = useful, 2 = not useful)
9. Telegram bot for DAs: receive messages, report rain, planting progress and pest sightings with photos
10. Reach dashboard by woreda, with women and youth shown separately

## Rules

- **Commits:** commit only as the configured git user. Never add Co-Authored-By, Claude-Session, "Generated with Claude Code" or any other AI attribution to commit messages or PR descriptions.
- **Official source:** messages credit EMI forecasts. Never present our own forecast as official. Open-Meteo is for the demo only (its free tier is non-commercial).
- **No own agronomy:** crop, fertilizer and pesticide advice comes only from regional bureaus, MoA or EIAR (for example HaFAS). The system fills in weather and timing; it never invents rates or product names.
- **Pest alerts:** relay officially approved alerts only; never diagnose.
- **Data protection (Proclamation 1321/2024):** host in Ethiopia; collect only phone, name, language, kebele and consent; record consent with a timestamp; make deletion and export possible.
- **Low bandwidth and basic phones:** no farmer-facing app. Keep dashboard pages light.
- **Messages:** one SMS or a 30-second call; name the area, the days and one action; plain words for confidence ("likely"), no percentages.
- **Secrets:** API keys only in environment variables, never in the repo.
- Write tests for the rule engine and anything that sends messages.
