"""The bot's conversations, without anything from Telegram itself.

An event goes in (words, a button, a photo or a place) and replies come out.
Each conversation is a list of steps. A step asks something and takes the
answer. What has been answered so far is kept with the agent, so a restart of
the server loses nothing.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.contrib.gis.geos import Point
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone

from advisories.languages import AMHARIC, LANGUAGES, OROMO, weekday
from advisories.models import Batch, Crop, Message, MessageText
from audit.models import record
from climate.models import ForecastDay
from config.clock import today
from farmers import services
from farmers.models import Consent, Farmer
from farmers.phones import InvalidPhone, decrypt, encrypt, mask, normalise

from .models import BOT_LANGUAGES, Agent, FieldReport
from .texts import say


@dataclass(frozen=True)
class Event:
    """What the agent just did."""

    text: str = ""
    button: str = ""
    photo: bytes | None = None
    location: tuple[float, float] | None = None  # latitude, longitude


@dataclass
class Reply:
    text: str
    buttons: list[tuple[str, str]] = field(default_factory=list)  # label, data
    menu: list[str] = field(default_factory=list)
    voice: Path | None = None
    delete_theirs: bool = False  # remove the agent's own message, for phone numbers


class NotUnderstood(Exception):
    """The answer doesn't fit the question. Holds the key of the text to say."""


SKIP = "skip"
OWN_NAMES = {AMHARIC: "አማርኛ", OROMO: "Afaan Oromoo", "en": "English"}

# --- Entry -----------------------------------------------------------------------------


@transaction.atomic
def handle(telegram_id: int, event: Event) -> list[Reply]:
    """Answer one thing that someone wrote or pressed."""
    agent = Agent.objects.select_for_update().filter(telegram_id=telegram_id).first()
    words = event.text.strip()
    command, _, rest = words.partition(" ")
    command = command.split("@")[0].lower()

    if agent is None:
        return _link(telegram_id, rest.strip()) if command == "/start" else _unknown()
    if not agent.is_active:
        return [Reply(say("inactive", agent.language))]

    chosen = COMMANDS.get(command) or _menu_choice(agent, words)
    if chosen:
        agent.state = {}
        replies = chosen(agent)
    elif agent.state:
        replies = _continue(agent, event)
    elif event.button:
        replies = [Reply(say("old_button", agent.language)), menu(agent)]
    else:
        replies = [Reply(say("not_understood", agent.language)), menu(agent)]
    agent.save(update_fields=["state", "language"])
    return replies


def _unknown() -> list[Reply]:
    texts = [say("unknown", language) for language in (OROMO, AMHARIC, "en")]
    return [Reply("\n\n".join(texts))]


def _link(telegram_id: int, code: str) -> list[Reply]:
    """Connect a Telegram account to an agent. The code works once."""
    if not code:
        return _unknown()
    agent = (
        Agent.objects.select_for_update()
        .filter(code=code.upper(), code_until__gte=timezone.now(), is_active=True)
        .first()
    )
    if agent is None:
        return [Reply("\n\n".join(say("code_wrong", lang) for lang in (OROMO, AMHARIC, "en")))]
    agent.telegram_id, agent.linked_at = telegram_id, timezone.now()
    agent.code = agent.code_until = None
    agent.state = {"flow": "language", "step": 0, "data": {}}
    agent.save()
    record(None, "agent.linked", f"{agent.name} linked their Telegram to {agent.woreda}")
    welcome = say("linked", agent.language, name=agent.name, woreda=_place(agent))
    return [Reply(welcome), _ask(agent)]


def _place(agent: Agent) -> str:
    return agent.woreda.name_in(agent.language)


def menu(agent: Agent) -> Reply:
    labels = [say(key, agent.language) for key in MENU]
    return Reply(say("menu", agent.language), menu=labels)


def _menu_choice(agent: Agent, words: str) -> Callable | None:
    """A press on the menu arrives as its words, in the agent's language."""
    for key, action in MENU.items():
        if words and words == say(key, agent.language):
            return action
    return None


# --- Steps -----------------------------------------------------------------------------


def start(flow: str, **data) -> Callable[[Agent], list[Reply]]:
    def begin(agent: Agent) -> list[Reply]:
        agent.state = {"flow": flow, "step": 0, "data": dict(data)}
        return [_ask(agent)]

    return begin


def _ask(agent: Agent) -> Reply:
    """The question of the step the agent is at."""
    step = _step(agent)
    question = say(f"ask_{step}", agent.language)
    if step == "agree":
        question = f"{question}\n\n{services.consent_text(agent.state['data']['language']).text}"
    return Reply(question, buttons=[(label, f"{step}:{value}") for label, value in _choices(agent)])


def _step(agent: Agent) -> str:
    return FLOWS[agent.state["flow"]][agent.state["step"]]


def _choices(agent: Agent) -> list[tuple[str, str]]:
    """The buttons of a step, as (label, value)."""
    step, language = _step(agent), agent.language

    def options(prefix: str, *values: str) -> list[tuple[str, str]]:
        return [(say(f"{prefix}_{value}", language), value) for value in values]

    skip = [(say("skip", language), SKIP)]
    yes_no = [(say("yes", language), "yes"), (say("no", language), "no")]
    match step:
        case "bot_language":
            return [(OWN_NAMES[code], code) for code, _ in BOT_LANGUAGES]
        case "kind":
            return options("kind", *FieldReport.Kind.values)
        case "rain":
            return options("rain", *FieldReport.Rain.values)
        case "crop":
            crops = [(crop.name_in(language), str(crop.pk)) for crop in Crop.objects.all()[:20]]
            return [*crops, (say("crop_other", language), "other")]
        case "planted":
            return options("planted", "0", "25", "50", "75", "100")
        case "language":
            return [(OWN_NAMES[code], code) for code in LANGUAGES]
        case "agree":
            return yes_no
        case "gender":
            return options("gender", *Farmer.Gender.values) + skip
        case "youth":
            return yes_no + skip
        case "photo" | "note" | "name":
            return skip
        case _:
            return []


def _continue(agent: Agent, event: Event) -> list[Reply]:
    """Take the answer to the current step, then ask the next question or finish."""
    step, data = _step(agent), agent.state["data"]
    try:
        value = _answer(step, event, [value for _, value in _choices(agent)])
    except NotUnderstood as problem:
        return [
            Reply(say(str(problem), agent.language), delete_theirs=step == "phone"),
            _ask(agent),
        ]
    data[step] = value

    if step == "kind":
        agent.state = {"flow": value, "step": 0, "data": {}}
        return [_ask(agent)]
    if step == "agree" and value == "no":
        agent.state = {}
        return [Reply(say("not_agreed", agent.language)), menu(agent)]
    if agent.state["step"] + 1 < len(FLOWS[agent.state["flow"]]):
        agent.state["step"] += 1
        question = _ask(agent)
        question.delete_theirs = step == "phone"
        return [question]
    finish, agent.state = FINISH[agent.state["flow"]], {}
    return [finish(agent, data), menu(agent)]


def _answer(step: str, event: Event, choices: list[str]) -> str | list | None:
    """The answer in the form it's stored. Raises NotUnderstood when it doesn't fit."""
    if event.button:
        asked, _, value = event.button.partition(":")
        if asked != step or value not in choices:
            raise NotUnderstood("old_button")
        return None if value == SKIP else value
    if step == "photo" and event.photo:
        return _keep_photo(event.photo)
    if step == "place" and event.location:
        return list(event.location)
    words = " ".join(event.text.split())
    if not words or words.startswith("/"):
        raise NotUnderstood("not_understood")
    if step == "phone":
        try:
            return encrypt(normalise(words))  # never in plain sight, not even for a minute
        except InvalidPhone:
            raise NotUnderstood("phone_wrong") from None
    if step in ("place", "kebele", "name"):
        return words[:120]
    if step == "note":
        return mask(words)[:1000]
    raise NotUnderstood("not_understood")


def _keep_photo(photo: bytes) -> str:
    """Save the photo at once. The report points to it when it's finished."""
    draft = FieldReport()
    draft.photo.save("photo.jpg", ContentFile(photo), save=False)
    return draft.photo.name


# --- What happens at the end -----------------------------------------------------------


def _save_language(agent: Agent, data: dict) -> Reply:
    agent.language = data["bot_language"]
    return Reply(say("linked", agent.language, name=agent.name, woreda=_place(agent)))


def _save_report(kind: str) -> Callable[[Agent, dict], Reply]:
    def save(agent: Agent, data: dict) -> Reply:
        place = data.get("place")
        shared = isinstance(place, list)
        crop = data.get("crop")
        FieldReport.objects.create(
            agent=agent,
            woreda=agent.woreda,
            kind=kind,
            rain=data.get("rain") or "",
            crop_id=int(crop) if crop and crop != "other" else None,
            planted_percent=int(data["planted"]) if data.get("planted") else None,
            photo=data.get("photo") or "",
            place="" if shared else place or "",
            point=Point(place[1], place[0], srid=4326) if shared else None,
            note=data.get("note") or "",
        )
        # The same answer for every report. The bot never says what a pest is or what to do.
        return Reply(say("report_saved", agent.language))

    return save


def _save_farmer(agent: Agent, data: dict) -> Reply:
    new = services.NewFarmer(
        phone=decrypt(data["phone"]),
        language=data["language"],
        woreda=agent.woreda,
        kebele=data["kebele"],
        name=data.get("name") or "",
        gender=data.get("gender") or "",
        is_youth={"yes": True, "no": False}.get(data.get("youth")),
    )
    try:
        services.register(new, Consent.How.TELEGRAM)
    except services.NotRegistered:
        return Reply(say("not_registered", agent.language))
    return Reply(say("registered", agent.language))


# --- Messages for the agent's woreda ---------------------------------------------------


def show_messages(agent: Agent) -> list[Reply]:
    recent = Message.objects.filter(
        woreda=agent.woreda,
        status=Message.Status.APPROVED,
        batch__status=Batch.Status.SENT,
        batch__day__gte=today() - timedelta(days=7),
    ).select_related("batch", "woreda")
    replies = [reply for message in recent for reply in describe(message, agent.language)]
    if not replies:
        replies = [Reply(say("no_messages", agent.language, woreda=_place(agent)))]
    return [*replies, menu(agent)]


def describe(message: Message, language: str) -> list[Reply]:
    """A message with what an agent needs to explain it: the rain by day, and the source."""
    is_draft = bool(message.blockers())
    if is_draft and not settings.DEMO_MODE:
        return []  # unchecked words go to nobody
    bodies = {body.language: body.text for body in message.bodies.all()}
    # An agent who uses English still speaks to farmers in their language.
    wanted = [language] if language in bodies else list(bodies)
    lines = [bodies[code] for code in wanted]
    days = ForecastDay.objects.latest_for(message.woreda, message.batch.day)[:7]
    if days:
        named = ", ".join(f"{_short_day(day.date, language)} {day.rain_mm:.0f}" for day in days)
        lines.append(say("rain_line", language, days=named))
    if source := _source(message):
        lines.append(say("advice_from", language, source=source))
    if is_draft:
        lines.append(say("test_only", language))
    replies = [Reply("\n\n".join(lines))]
    for note in message.voice_notes.filter(language__in=wanted):
        replies.append(Reply("", voice=Path(note.file.path)))
    return replies


def _short_day(day, language: str) -> str:
    return f"{day:%a}" if language == "en" else weekday(day, language)


def _source(message: Message) -> str:
    if message.product == Message.OFFICIAL:
        return f"{message.batch.source}, {message.batch.reference}"
    action = MessageText.objects.filter(kind="action", key=message.action).first()
    return f"{action.source} {action.source_url}".strip() if action else ""


def _cancel(agent: Agent) -> list[Reply]:
    return [Reply(say("cancelled", agent.language)), menu(agent)]


# --- Which steps belong to which conversation ------------------------------------------

FLOWS = {
    "language": ["bot_language"],
    "report": ["kind"],
    "rain": ["rain", "note"],
    "planting": ["crop", "planted", "note"],
    "pest": ["crop", "photo", "place", "note"],
    "farmer": ["language", "agree", "phone", "kebele", "name", "gender", "youth"],
}
FINISH = {
    "language": _save_language,
    "rain": _save_report(FieldReport.Kind.RAIN),
    "planting": _save_report(FieldReport.Kind.PLANTING),
    "pest": _save_report(FieldReport.Kind.PEST),
    "farmer": _save_farmer,
}
MENU = {
    "menu_messages": show_messages,
    "menu_report": start("report"),
    "menu_register": start("farmer"),
    "menu_language": start("language"),
}
COMMANDS = {
    "/start": lambda agent: [menu(agent)],
    "/help": lambda agent: [menu(agent)],
    "/messages": show_messages,
    "/report": start("report"),
    "/register": start("farmer"),
    "/language": start("language"),
    "/cancel": _cancel,
}
