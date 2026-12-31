# Showing the demo in five minutes

For a meeting with the regional bureau, MoA, EMI or ATI. It works without internet.

## Before the meeting

- [ ] Start it with `docker compose up`, and wait until http://localhost:8000/ opens.
- [ ] Turn the internet off and run `docker compose exec web python manage.py rehearse_demo`. It walks through everything once and puts it back.
- [ ] Sign in as `zone`. If you lost the password, run `setup_demo --new-passwords`.
- [ ] Open the [screenshots](screenshots/README.md) in another window. They're your plan B.
- [ ] Practise reading one Afaan Oromo and one Amharic message aloud, or ask someone to read them.

## The script

| Time | Click | Say |
|---|---|---|
| 0:00 | This week | "EMI already makes good forecasts. What's missing is the last step: what does it mean for a farmer in Boset this week, in their language, on a basic phone? This service does that step, for the programs you already have." |
| 0:30 | Point at Ada'a: the bars and the message | "Every Monday at six it writes one message for each woreda. In Ada'a the rains are starting, so it says to prepare the land and sow on time. The bars show the forecast the words come from." Read one message aloud. |
| 1:00 | "Why this message?" under Ada'a, then the heavy rain alert at the top | "It can always say why. These two woredas get 44 mm on Wednesday, so they have an alert: clean the drains before then. The advice comes from EMI's own bulletins." |
| 1:30 | Edit Lume, change a word, save. Reject one message with a reason | "Nothing goes out by itself. An officer checks every message, and can change or reject it. Who did what goes into a log that can't be changed or deleted here." |
| 2:15 | Approve the others, "Go to sending", tick the box, Send | "The officer sees how many farmers and SMS before sending. Today nothing is really sent, because these farmers are made up." After 20 seconds, "See deliveries" shows how many arrived. |
| 2:45 | Field reports, then the one with a photo | "It goes both ways. Development agents report rain, planting and pests from Telegram. The service never names a pest. The officer passes it to plant protection." |
| 3:30 | Reach, then "women", then "Page to print" | "This shows who was reached and whether it helped, with women and young people shown separately. Groups under five are hidden." |
| 4:15 | Stay on the page to print | "We'd like to try this in one zone in Kiremt 2027. We need three things: EMI's forecast, your office's approval of the advice and the crop calendar, and ten minutes of one officer in each woreda on Mondays." |
| 4:45 | | "Which zone would you choose?" |

After the meeting: `docker compose exec web python manage.py setup_demo --start-over`.

## With a real SMS

Only once AfroMessage works, a speaker has checked the messages and the office has approved the actions. Until all three are done, the page refuses to send. Then register the official's own number under Farmers, with their agreement, and add it to `SMS_ALLOWED_NUMBERS`. Set `SMS_BACKEND=afromessage` and start Docker again. Made-up farmers are skipped, and nobody outside the list can get anything.

## Questions you'll get

**How is this different from EMI's bulletins?**
It isn't a new forecast. It takes EMI's and says in one sentence what it means for one woreda this week, in the farmer's language, and credits EMI. [EMI's own bulletin](https://www.ethiomet.gov.et/documents/511/Monthly_Agromet_Bulletin_August_2025.pdf) says it should help farmers too, through a suitable channel. This is that channel. In the pilot only EMI's forecast is used. Today's weather is made up.

**ATI already has the 8028 line, and it sends alerts too. Why this?**
This isn't another line. It's the step before sending: a message written for each woreda from that week's forecast, checked by its own officer, with answers and field reports coming back. The messages could go out through 8028 instead of an SMS company. (8028 answers calls and also [pushes voice and SMS alerts](https://ethiopianembassy.be/?p=2646), so don't say that it doesn't.)

**MoA, ATI and PxD are already planning weather messages for millions of farmers. Does this fit?**
We'd like to be part of that, not beside it. That programme aims for [1 to 3 million farmers by 2027](https://www.povertyactionlab.org/initiative-project/scaling-agro-met-advisories-ethiopia), with EMI's forecasts. What this adds is the woreda: a message for each one, an officer who approves it, women and young people counted, and reports from development agents. It can run in one zone while the national programme grows.

**Who decides what farmers are told?**
Your officers. The advice is approved once by the bureau, and each week's messages by the woreda or zone. The service fills in the place, the days and the weather.

**What if the forecast is wrong?**
Messages say how likely it is, never that it's certain. Every forecast is kept and compared with the rain that fell, for each woreda, so after some months you can see how often it was right.

**Who owns the data, and where is it?**
The government partner, on a server in Ethiopia. We keep a number, a name, a language and a kebele, and gender and age group if the farmer wants, only with consent. Numbers are encrypted, and a farmer can stop or be deleted at any time.

**What does it cost?**
Mostly SMS. For every 1,000 farmers, with 800 using Afaan Oromo and 200 using Amharic, it's 1,200 SMS a week, or about 62,000 a year, plus alerts. Multiply by the price of one SMS. Amharic needs two SMS for a message, because its letters take more room.

**What about farmers who can't read?**
Agents get recordings to play to them, and there's a weekly script for local radio. Phone calls that read the message aloud are planned for the pilot.

**Are women reached?**
A household can have two numbers, so a woman gets the message herself. The Reach page shows women separately, so you'd notice if they were left out.

**How many farmers can it handle?**
The SMS company sets the speed. At five messages a second, 10,000 farmers take about 33 minutes. Alerts always go first.

**What if you stop working on it?**
It's ordinary, documented software (Django and PostgreSQL) that a ministry team can run and change by itself.

## If something goes wrong

| What you see | What to do |
|---|---|
| The page doesn't open | `docker compose ps`. If `web` isn't running, `docker compose up -d` |
| Messages stay "Waiting to be sent" | The worker isn't running: `docker compose up -d worker` |
| This week was already sent | `setup_demo --start-over` |
| Anything else | Go on with the screenshots. Nobody will mind |
