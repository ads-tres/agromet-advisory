# Build plan

Everything needed for a working demo by January 31, 2027, written so Claude Code can build it without stopping to ask. Steps 1 to 11 are done. Step 12 brings in the real weather.

- What only a person can do is in [HUMAN-TODO.md](HUMAN-TODO.md).
- The project's rules are in [CLAUDE.md](../CLAUDE.md). They win over this plan.

## Start Claude Code on this plan

Steps 1 to 11 are built. What's left is step 12, the real weather. It needs a computer with normal internet, with Docker Desktop running and the [GitHub CLI](https://cli.github.com) signed in with `gh auth login`, so Claude Code can push its work and open pull requests.

Use a second copy of the project. It has its own database, so the demo stays as it is.

```bash
git clone https://github.com/ads-tres/agromet-advisory.git agromet-real
cd agromet-real
cp .env.example .env
claude --permission-mode auto --remote-control
```

And paste this:

```text
/goal Every task under "Steps" in docs/PLAN.md is ticked, or marked BLOCKED with a reason; each step is pushed, with its pull request open, merged, or listed in docs/HUMAN-TODO.md; and the last run of check.py printed ALL CHECKS PASSED. Follow "How to work" in docs/PLAN.md: never wait for me, use the decisions listed there, put anything only I can do in docs/HUMAN-TODO.md, and carry on. Or stop after 80 turns.
```

To have something else built, add it to the plan as a new step and paste the same text.

| To | Do this |
|---|---|
| Keep it going | Leave the computer on, awake and online |
| See progress | `/goal`, or the ticked boxes below |
| Follow it from your phone | Open the session in the Claude app. `--remote-control` makes it appear there. If your plan or organization doesn't allow it, start without that part. |
| Accept its work | Merge the pull requests on GitHub in step order, with "Create a merge commit". Or merge only the newest one: each step contains the ones before it, and GitHub then marks those as merged too. It never waits for you, so do it whenever you like. |
| Stop | `/goal clear` |
| Pick up again after closing it | `claude --continue` |
| Run it for longer after it stops at 80 turns | Paste the `/goal` text again |

## How to work

Claude Code follows this loop in every session.

1. **Get the checks running.** With Docker: `docker compose run --rm web python check.py`. It needs a `.env`; if there isn't one, copy `.env.example`. On Ubuntu or in a cloud session without Docker: `bash scripts/setup-ubuntu.sh`, then `cd backend && .venv/bin/python check.py`.
2. **Find your place.** Run `git fetch`. If the newest `step-*` branch isn't merged into `main` yet, continue from that branch; otherwise start from `main`. The next piece of work is the first unticked task below.
3. **Branch.** One branch per step, named `step-N-short-name`, made from the step before it.
4. **Build one task at a time.** Write its tests with it. Run `check.py`, and commit only when it prints `ALL CHECKS PASSED`. Tick the task's box in the same commit.
5. **Finish the step.** Push the branch and open a pull request into `main` called `Step N: name`, with `gh pr create`, or `gh api` if that's refused. Say what was built, how it was checked and what was added to HUMAN-TODO. If pull requests can't be opened from here, list the branch in HUMAN-TODO instead.
6. **Go straight on to the next step.** Don't wait for the merge or for GitHub's checks. Never merge pull requests yourself.

**Decide instead of asking**

- Use the decisions below. If something isn't covered, pick the simplest option that's easy to undo, and add a row to the table.
- If something needs a person (a key, a translation, an agreement, a blocked website), add it to HUMAN-TODO, build against a fake or sample data, and carry on.
- If three different attempts at a task fail, write `BLOCKED:` and the reason next to it, and move on to the next task that doesn't depend on it.

**Leave these for a person, always**

- Sending a real SMS, call or Telegram message to anyone who isn't on the allowed list
- Spending money, putting the service online, or changing who can see the repo
- Deleting data or rewriting git history
- Anything that breaks a rule in CLAUDE.md

## Decisions already made

| Topic | Decision |
|---|---|
| Demo zone | East Shewa, Oromia. It's close to Addis Ababa, so it's easy to visit; Amharic and Afaan Oromo are both spoken there; and dry spells are a real risk. Set by `DEMO_ZONE`, so changing zone means changing one setting and reloading the data. |
| Woreda boundaries | OCHA's [COD-AB for Ethiopia](https://data.humdata.org/dataset/cod-ab-eth): 1,082 woredas with official codes, from the statistics agency and regional finance bureaus, reviewed December 2024. The [FEWS NET file](https://fews.net/ethiopia-admin-3-january-2020) from January 2020 is the fallback. |
| Rainfall history | [CHIRPS v3](https://chc.ucsb.edu/node/497), licensed CC BY 4.0. Don't use v2: [its production ends after December 2026](https://chc.ucsb.edu/node/245). |
| Forecast | Open-Meteo for the demo, behind an interface that EMI's feed can replace. |
| Rain compared with normal | EMI's own classes: under 50% much below normal, 50 to 75% below, 75 to 125% normal, over 125% above ([EMI bulletin, June 2024](https://www.ethiomet.gov.et/documents/158/11-20__june_2024.pdf)). When less than 10 mm is usual, the pages say "dry season" instead, because a percentage of almost nothing means nothing. |
| Heavy rain | More than 30 mm in 24 hours, the level EMI's bulletins call heavy ([EMI bulletin, September 2024](https://www.ethiomet.gov.et/documents/227/TEN_DAY_AGROMETEOROLOGICAL_BULLETIN_11_20_SEPTEMBER__2024.pdf)). |
| Rainy day | 1 mm or more. |
| Start of the rains | 20 mm within 5 days, with at least 3 rainy days, and no dry spell longer than 7 days in the 21 days after. This is a published definition for East Africa ([study](https://link.springer.com/content/pdf/10.1007/s00704-023-04433-0.pdf)); EMI should confirm it before the pilot. |
| Hail | Never predicted by this system. An officer can pass on an official hail warning. |
| Message source line | Name EMI only when the forecast came from EMI. While the demo runs on Open-Meteo, messages say it's a demo and not an official forecast. |
| Languages | Dashboard in English. Farmer messages in Amharic and Afaan Oromo. |
| SMS length | Afaan Oromo: one SMS, 160 characters. Amharic: up to two, 134 characters in total, because one SMS in Ethiopic script holds only 70. |
| Translations | Claude drafts them. They're marked Draft and can't go to real people until a named person marks them Reviewed. |
| Crop calendar | A sample, labelled "Sample, not approved", until the agriculture office provides one. |
| Sending | `SMS_BACKEND=log` by default, which only writes messages to the log. Real SMS goes only to numbers in `SMS_ALLOWED_NUMBERS`. |
| Farmer details | Phone, name (optional), language, kebele and consent, plus optional gender and youth, which the reach page in step 10 needs. |
| Dashboard pages | Rendered by Django with HTMX. All files served from the project, nothing from outside sites. Under 100 KB a page. |
| Maps | Drawn as SVG from simplified boundaries. No map tiles. |
| Time | Stored in UTC, shown and scheduled in Africa/Addis_Ababa. |
| Made-up woreda shapes | `load_boundaries --sample` loads rough shapes named after East Shewa's woredas, with codes that start with `SAMPLE`. Loading the real file removes them. |
| Speed of sending | One sender goes through the queue, at most 5 a second for real SMS (`SMS_PER_SECOND`), warnings and alerts first. Farmers who are skipped take no time. Celery's own limit ran at a quarter of the speed it was given. |
| One weekly message a week | If Monday's messages couldn't be made, they can be made later that week, and still count for that week. Running it again only fills gaps, and changes nothing once they're sent. |
| Files in Docker | Photos and downloads go into volumes, not into the project's folder. On Linux that folder belongs to someone else than the user in the container. |
| Real data | In a second copy of the project, so that the demo and the real weather each have their own database. |
| Example settings | `.env.example` starts the demo: made-up weather, set on 22 June 2026, nothing sent. The README says what to change for real data. |
| Demo people | Their names end in "(demo)", and the pest photo is a drawing that says so. |
| What counts as reached | Only the weekly message, so that one message is one farmer. "Sent" includes the ones that failed afterwards. |
| Small groups | Any number from 1 to 4 is shown as "under 5", in the table, the bars, the download and the API. |
| Answers in a demo | In demo mode the made-up farmers seem to get the message and answer a few seconds after sending. Real farmers' numbers are never made up. |
| Pest reports | The bot thanks the agent and says nothing else. The officers' page says that only a plant protection expert can name it, and lets them write down who it was passed to. |
| Farmers' numbers on Telegram | The bot deletes the agent's message with the number as soon as it has read it, and keeps it encrypted during the conversation. |
| Agents' codes | They work once, for a week, and are shown once. |
| Starting the bot | Only with `docker compose --profile telegram up`, because it needs a token. |
| Trying again | A message is claimed before it's sent, so two workers can't send it twice. When the connection breaks halfway, it's marked "not sure" and isn't tried again. A message that's stuck for a day isn't sent at all, because old weather advice can do harm. |
| AfroMessage's fields | Taken from its public client packages, because its own reference couldn't be read. `send_test_sms` checks them with one real SMS. |
| How farmers learn about 1 and 2 | It's part of the consent text, because the messages themselves have no room for it. |
| Phone numbers | Encrypted with `PHONE_KEY`, found again through a keyed hash, and shown to officers only by their last three digits. Log lines and error pages hide anything that looks like a number. |
| Kebeles | Typed in at registration and remembered, because there's no official list of them yet. |
| Young people | 15 to 29 years old, as in Ethiopia's youth policy. |
| Farmers who stop | They get nothing more at once. Their data stays until someone deletes it, so that they aren't added again by mistake. |
| Made-up farmers | Their numbers start with a 0 after +251, which no real mobile number does, so nobody can get a message by accident. |
| Who does what | Woreda officers check and approve their own woreda. Zone officers check the whole zone and send. Administrators can do everything. |
| Urgent alerts | They need approval too, on their own sheet above the week's messages. |
| Changing the words | An officer's edit undoes the approval, and doesn't replace the check by a speaker of the language. |
| Demo mode | `DEMO_MODE` lets unchecked messages be "sent" to the log. They can never go out as real SMS. |
| Wrong passwords | After 5 in 15 minutes, that name has to wait 5 minutes. |
| Browser test | Optional, in `requirements-browser.txt`, because the browser is a big download. GitHub runs it on every pull request. |
| How messages are put together | A statement, an action and a few words, inside a frame for SMS, voice or radio. Each piece is translated and checked once, instead of 48 whole templates. |
| Actions | One for each kind of message, taken from EMI's bulletins of 2024 to 2026, with the link. Each still needs an office's approval for the zone. |
| Words for confidence | Dry forecasts say "the chance of dry weather is high". "No rain, high chance" could be read the wrong way. |
| Dates in messages | The Ethiopian calendar. Days of the week when everything is within 7 days, otherwise a date. |
| End of an SMS | "-Meteorology" when the forecast is EMI's, "-Only a test" in the demo. |
| Seasons | EMI's three: Belg from February to May, Kiremt from June to September, Bega from October to January. A zone can have its own dates. |
| Likely and very likely | A chance of rain from 60% is "likely" and from 80% "very likely". Below that, "possible". This is the project's own starting point; EMI should confirm it. |
| Dry spell warnings | Only in a rainy season, and only while a crop is growing. Dry weeks in Bega are normal. |
| False start | When 20 mm comes but more than 7 dry days follow, farmers are told to wait instead of plant. |
| Rain forecast this far ahead | Heavy rain: 5 days. Everything else must begin within 7 days. Later days are too uncertain. |
| Reading rainfall maps | Django's own map support reads the files, so xarray, rioxarray and geopandas aren't installed. That keeps the download small on slow connections. |
| Made-up weather | `load_sample_weather` gives each woreda one of five stories, so a demo shows every kind of message. It's marked Sample and never mixes with real data. |
| Date shown in a demo | `DEMO_DATE` makes the app act as if it's that day, because January is dry and the messages that matter are in June. |
| First start with Docker | The `web` service prepares the database by itself. |

## Steps

### Step 1: Project setup

- [x] Django with PostGIS, Celery and Redis, Docker Compose, health check, tests and lint

### Step 2: Woredas

Branch `step-2-woredas`, app `geo`.

- [x] Confirm `docker compose up --build` starts all five services and `/api/health` answers. A GitHub job now does this on every pull request.
- [x] Models for region, zone, woreda and kebele: names in English, Amharic and Afaan Oromo, official code, boundary, a point inside the boundary, whether it's a town, and the data source
- [x] `data/fetch_boundaries.py`: downloads the woreda boundaries, tries the fallback if the first source fails, and records source, date and licence in `data/README.md`
- [x] `manage.py load_boundaries --file <path>`: reads GeoJSON or a zipped shapefile, repairs broken shapes, and can run twice without creating duplicates
- [x] `manage.py set_demo_zone`: marks the woredas of `DEMO_ZONE` and prints them. Expect about ten rural woredas plus towns; leave towns out of farmer messages.
- [x] API: list of woredas, one woreda with a simplified boundary, and `/api/locate?lat=&lon=`, which says which woreda a point is in
- [x] Admin pages with search and a map preview
- [x] A small made-up sample (three square woredas) in `backend/tests/fixtures/`, so tests never need the download

**Done when** the demo woredas are listed, and the inner point of each one is located back to the same woreda.
**If the download is blocked,** finish with the sample and add the download to HUMAN-TODO.

### Step 3: Rainfall and forecasts

Branch `step-3-weather`, app `climate`.

- [x] Models: daily rain, normal rain for each ten-day period (1991 to 2020 average, 20th and 80th percentile), and daily forecast. Keep every forecast by the date it was issued, so accuracy can be measured.
- [x] CHIRPS v3 reader: reads only the demo zone's area from the files under `https://data.chc.ucsb.edu/products/CHIRPS/v3.0/`, saves what it has read in `data/raw/`, and resumes after a dropped connection. List the folders first, because the product page doesn't give the file names.
- [x] Average per woreda, weighted by how much of each grid cell lies inside it
- [x] `manage.py load_rainfall_normals` (ten-day files) and `manage.py load_rainfall --days 400` (daily files)
- [x] Forecast interface with three sources: Open-Meteo, EMI (a placeholder that says it isn't connected) and saved sample data
- [x] Open-Meteo: one request for all demo woredas, 16 days, with rain, chance of rain, and minimum and maximum temperature. Show its credit wherever the forecast appears.
- [x] Schedule: forecast every day at 05:30, rainfall every week. Running twice updates instead of duplicating. Failures show in the admin.
- [x] Forecast check: compares past forecasts with measured rain and gives a hit rate per woreda, for the pitch
- [x] `manage.py weather_summary`: for each woreda, the last 30 days of rain, EMI's class against normal, and the next 7 days

**Done when** `weather_summary` prints sensible numbers for every demo woreda, and the averaging is tested on a tiny grid worked out by hand.
**If the data sites are blocked,** use sample data and add the domains to HUMAN-TODO.

### Step 4: Rule engine

Branch `step-4-rules`, folder `advisories/engine/`. Plain Python with no database or network, so it's easy to test.

- [x] Clear inputs and outputs: weather, season and thresholds go in; a list of advisories comes out, each with its product, days, confidence word, the numbers behind it, and an action key
- [x] Thresholds stored in the database with a version, a source and who approved them. None are written into the rules.
- [x] Season calendar (Belg, Kiremt, Bega) and crop windows for each zone
- [x] Weekly outlook: rainy days, wettest day, longest dry stretch, wetter or drier than usual
- [x] Start of the rains and planting window, using the definition above
- [x] Dry spell warning: 7 or more dry days ahead during the growing season
- [x] Heavy rain alert, using the level above
- [x] Harvest window: 5 or more dry days in a row during a crop's harvest period
- [x] Confidence from the chance of rain: possible, likely, very likely
- [x] Limits: one weekly message per woreda, and at most one urgent alert a day, most serious first
- [x] `manage.py explain_advisories --woreda <name> --date <date>`: prints which rules fired and why
- [x] Replay the last three seasons and write `docs/replay.md`: how many messages a farmer in each woreda would have received

**Done when** every rule is tested just below, at and just above its threshold, and with missing data.

### Step 5: Messages in Amharic and Afaan Oromo

Branch `step-5-messages`, app `advisories`.

- [x] Templates by product, language and channel, with `{woreda}`, `{days}` and `{action}`. Draft or Reviewed, with the reviewer's name and date. Any edit sets it back to Draft.
- [x] Action texts, each with a source link and who approved it. Take the first set only from published EMI bulletins. No rates, doses or product names.
- [x] Day names and day ranges in both languages
- [x] SMS length counter for both scripts. In Afaan Oromo, replace curly apostrophes with straight ones, because a single curly one cuts the limit from 160 to 70.
- [x] A test that fills every template with every demo woreda's name and fails if one is too long
- [x] Voice script for each message, and a one-page weekly radio script for the zone
- [x] `docs/translations.md` for reviewers: English meaning, draft, and a column for corrections

**Done when** every product has a message in both languages within the length limit, and a Draft template is refused for real sending.

### Step 6: Officer dashboard

Branch `step-6-dashboard`.

- [x] Roles: woreda officer (own woreda only), zone officer (whole zone), administrator
- [x] A weekly batch made automatically on Mondays at 06:00, moving from Draft to In review, Approved and Sent
- [x] This week's page: each woreda's message, why it was made, and its length
- [x] Edit, approve, or reject with a reason. The original text is kept.
- [x] Official alert form for pest, hail or EMI warnings. The source and its reference are required.
- [x] Send page: number of farmers and SMS, then a second confirmation. Refuses Draft translations unless demo mode is on.
- [x] A log of who created, edited, approved and sent what, which can't be edited
- [x] Zone map of rain against normal
- [x] Review and approve work without JavaScript. Repeated failed logins are slowed down.

**Done when** a browser test signs in as a zone officer, edits a message, approves the week and sends it to the log; a woreda officer is refused another woreda; and every page is under 100 KB.
**If a test browser can't be installed,** use Django's test client.

### Step 7: Farmers and consent

Branch `step-7-farmers`, app `farmers`.

- [x] Farmer, household (up to two phone numbers, so women get their own) and consent: what was agreed, which wording, who recorded it, when, and when it was withdrawn
- [x] Phone numbers encrypted, with a keyed hash for looking them up. Accept 09, 07 and +251 forms and store one form. Catch duplicates.
- [x] Registration form with the consent text in the farmer's language. It can't be saved without consent.
- [x] CSV import that reports problems row by row
- [x] Stop word in each language, which ends messages at once
- [x] Export or delete one farmer's data. Deleting keeps only anonymous counts.
- [x] `manage.py seed_demo_farmers`: 300 made-up farmers, marked as demo, who never receive real messages

**Done when** a test proves that full phone numbers never appear in the database, logs or error pages.

### Step 8: SMS and replies

Branch `step-8-sms`, app `messaging`.

- [x] Sending interface with two versions: `log` (default) and `afromessage`. Read [AfroMessage's API reference](https://afromessage.com/developers) before writing it. From its [Dart package](https://pub.dev/packages/afromessage_dart): the base address is `https://api.afromessage.com/api`, with `POST /send`, `POST /bulk_send`, a bearer token, and an `acknowledge` field in the reply.
- [x] Safety switch: real sending refuses any number that isn't in `SMS_ALLOWED_NUMBERS`, and refuses everything when the list is empty
- [x] A record of every message and its status, so that trying again never sends it twice
- [x] Background sending with a speed limit and retries. One failure doesn't stop the rest.
- [x] Delivery reports and incoming replies, protected by a secret
- [x] Replies: 1 means useful, 2 means not useful, and the stop word ends messages. Anything else is kept for an officer to read.
- [x] Cost estimate per batch from `SMS_PRICE_BIRR`, left empty until the price is known

**Done when** tests show that sending a batch twice gives each farmer one message, and that an unlisted number is refused.

### Step 9: Telegram bot for development agents

Branch `step-9-telegram`, app `telegram_bot`.

- [x] Its own `bot` service in Docker Compose. Without a token it stops with a clear message.
- [x] Linking: an officer creates a one-time code and the agent sends `/start CODE`. Anyone else is politely refused.
- [x] Approved messages for the agent's woreda, with talking points and an optional recorded voice note
- [x] `/report` with buttons: rain, planting progress, or a pest sighting with crop, photo, place and note
- [x] Pest reports get one answer: it has been sent to the woreda office. The bot never names a pest or a treatment.
- [x] Register a farmer, with consent
- [x] Field reports page on the dashboard, marked New, Checked or Passed on, with CSV export
- [x] Amharic, Afaan Oromo or English

**Done when** every conversation is tested with made-up Telegram updates, with no token needed.

### Step 10: Reach and feedback

Branch `step-10-reach`.

- [x] For each week and woreda: registered, sent, delivered, replied and found useful, with women and youth shown separately
- [x] Hide any group of fewer than 5 people
- [x] Change over the weeks, as a table and a small chart
- [x] CSV export and a one-page summary to print for officials
- [x] API with totals only, for ministry systems

**Done when** the totals match a small example worked out by hand.

### Step 11: Demo rehearsal

Branch `step-11-demo`.

- [x] `manage.py setup_demo`: one command that loads the zone, weather, farmers, users and this week's messages, and prints the new passwords once. Safe to run again.
- [x] The whole demo works with no internet, using saved weather, because meeting rooms often have a poor connection
- [x] `docs/DEMO.md`: a five-minute script with what to click, what to say, and answers to likely questions (how this differs from EMI and ATI, who owns the data, what it costs)
- [x] Screenshots of every page in `docs/screenshots/`
- [x] `docs/ARCHITECTURE.md`: one page on how data flows and where personal data is kept
- [x] Security: `manage.py check --deploy` is clean, no known problems in the packages, no secrets in the git history
- [x] Start from a fresh clone and follow only the README

**Done when** the fresh clone reaches a sent demo message by following the README alone.

### Step 12: Real places and weather

Branch `step-12-real-data`. Needs a computer with normal internet. The workspace that built steps 2 to 11 couldn't reach these sites, so this code has only met made-up answers from them. Work in a second copy of the project, as "Real data" in the README says.

- [ ] Fetch the woreda boundaries, load them and set the demo zone. It should list about ten rural woredas. Put any that have no Amharic or Afaan Oromo name in HUMAN-TODO, for a speaker
- [ ] Load the normal rainfall and the last 400 days from CHIRPS v3. If its folders or file names are different, fix `climate/chirps.py` and use the real listing in a test. Compare the last ten days with EMI's newest bulletin: the zone should look about as wet or dry in both
- [ ] Fetch the Open-Meteo forecast and read this week's messages. Each one should follow from the numbers next to it
- [ ] Run `setup_demo` and `rehearse_demo` there

**Done when** `weather_summary` lists rain for every woreda, and the weather page no longer says that something is made up.

## After the demo

These need an agreement or money first, so they aren't part of the plan above.

| Addition | Needs |
|---|---|
| EMI's own forecasts | Data agreement with EMI |
| Recorded voice calls | A voice provider and local recordings |
| Fertilizer and lime timing | Access to the national HaFAS advice through MoA or EIAR |
| Local market prices | Price data from ATI |
| Official pest and disease alerts | MoA or EIAR adding this service to their list |
| Tigrinya | A reviewer |
| Real farmers | A server in Ethiopia, and the data protection steps in HUMAN-TODO |
