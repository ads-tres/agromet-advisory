# How it works

```mermaid
flowchart LR
  subgraph Outside
    EMI["EMI forecast<br/>(Open-Meteo in the demo)"]
    CHIRPS["CHIRPS v3 rainfall"]
    SMSCO["AfroMessage"]
    TG["Telegram"]
  end
  subgraph Server["One server, in Ethiopia"]
    CL["climate<br/>rain and forecasts per woreda"]
    ADV["advisories<br/>rules, words, approval"]
    DASH["dashboard<br/>officers' pages"]
    MSG["messaging<br/>sending and replies"]
    FARM["farmers<br/>numbers and consent"]
    BOT["telegram_bot<br/>agents and field reports"]
    LOG["audit<br/>who did what"]
  end
  EMI --> CL
  CHIRPS --> CL
  CL --> ADV
  ADV <--> DASH
  ADV --> MSG
  FARM --> MSG
  MSG <--> SMSCO
  BOT <--> TG
  BOT --> FARM
  ADV --> BOT
  DASH --> LOG
```

## A week

1. **Every morning at 05:30** the forecast is saved for each woreda. Old ones are kept, to check how often they were right. Rainfall comes on Sundays.
2. **Monday at 06:00** the rules run for each woreda. They're plain Python in `advisories/engine`, and all their numbers are in the database with a source. Heavy rain is looked for every morning.
3. **The words** are put together from texts that a speaker has checked and actions that an office has approved, in Amharic and Afaan Oromo.
4. **Officers** check, change, approve or reject each message. A zone officer sends them.
5. **One sender** goes through the queue, alerts first, at the speed the SMS company allows (`SMS_PER_SECOND`). A message is claimed before it's sent, so nobody gets it twice.
6. **Delivery reports, answers and field reports** come back and show on the dashboard.

## Parts

| Part | Job |
|---|---|
| `web` | Django: officers' pages, admin, API, and the addresses for SMS replies |
| `worker` | Celery: fetching data, writing messages, sending |
| `beat` | Starts the scheduled jobs. The times are in `CELERY_BEAT_SCHEDULE` |
| `db` | PostgreSQL with PostGIS: everything that's kept, except photos and recordings, which are in the `uploads` volume. Back up both |
| `redis` | Hands jobs to the worker. Holds nothing about farmers |
| `bot` | Telegram, only when there's a token |

## Where personal data is

| What | Where | Protection |
|---|---|---|
| Farmers' phone numbers | `farmers_farmer`, encrypted | `PHONE_KEY`. Found again through a keyed hash. Officers see three digits, and the whole number only in a farmer's own download. Logs and error pages hide numbers |
| Name, language, kebele, optional gender and age group | `farmers_farmer` | Only officers of that woreda or zone |
| Consent: the words, the time, by whom | `farmers_consent` | Can't be skipped. Withdrawn by the stop word or an officer |
| What was sent and answered | `messaging_outboundmessage` | No number. When a farmer is deleted, only a count stays |
| Field photos and places | the `uploads` volume, `telegram_bot_fieldreport` | Random file names, shown only to officers of that woreda |
| Farmers' own words | `messaging_inboundmessage` | Phone numbers in them are hidden. Deleted with the farmer |
| Agents: name, woreda, Telegram number | `telegram_bot_agent` | Seen only by officers. An agent can be switched off |
| Officers: name, role, password | `auth_user`, `dashboard_officer` | Passwords are kept only as a hash |
| Who did what | `audit_entry` | The database refuses to change or delete entries |

**What leaves the server:** a number and a message to the SMS company, and approved messages to linked agents on Telegram. The forecast request contains only map points. On the Reach page, its printout, its spreadsheet and the API, totals under 5 are hidden.

## Changing things

| To | Change |
|---|---|
| Use EMI's feed | `climate/forecasts/emi.py`, then `FORECAST_SOURCE=emi`. Messages then credit EMI by themselves |
| Change when a rule fires | Admin, Rule settings: save a new version |
| Change the words | Admin, Message texts. They go back to Draft until someone checks them |
| Add a language | `advisories/languages.py`, a column in `message_texts.csv`, `consent_texts.csv` and `bot_texts.csv` |
| Add another zone | Load the boundaries, then `set_demo_zone`. Covering several zones at once needs a small change there |
| Use another SMS company | One class in `messaging/gateways.py` |
