"""Put an advisory into words, for an SMS, a voice call or the radio."""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date

from climate.forecasts import source_named
from climate.models import ForecastDay
from geo.models import Woreda, Zone

from .engine import Advisory
from .languages import LANGUAGES, OROMO, day_range, join, long_day_range, weekday
from .models import MessageText, Season
from .sms import MOST_PARTS, SmsSize, measure, plain

SMS, VOICE, RADIO = "sms", "voice", "radio"
MOST_VOICE_WORDS = 65  # about 30 seconds read calmly

Kind = MessageText.Kind


class MissingText(Exception):
    """A piece of the message has no text in this language."""


class Texts:
    """All message texts, read once. Remembers which pieces a message used."""

    def __init__(self):
        self._texts = {(t.kind, t.key, t.language): t for t in MessageText.objects.all()}
        self.used: list[MessageText] = []

    def get(self, kind: str, key: str, language: str) -> str:
        found = self._texts.get((kind, key, language))
        if found is None:
            raise MissingText(
                f"No {LANGUAGES[language]} text for {kind} {key}. Run load_message_texts."
            )
        self.used.append(found)
        return found.text


@dataclass(frozen=True)
class Rendered:
    """A finished message, and anything that stops it from going to real people."""

    text: str
    language: str
    channel: str
    size: SmsSize | None = None
    blockers: list[str] = field(default_factory=list)


def fill(text: str, values: Mapping[str, str]) -> str:
    """Fill the {blanks}. Unlike str.format, a text can't reach into Python objects."""
    return re.sub(r"\{(\w+)\}", lambda blank: str(values[blank.group(1)]), text)


def _statement(texts: Texts, advisory: Advisory, language: str, today: date, spoken: bool) -> str:
    rainy = [date.fromisoformat(day) for day in advisory.evidence.get("rainy_dates", [])]
    if advisory.action == "outlook_mixed":
        days = join([weekday(day, language) for day in rainy], language)
    else:
        say = long_day_range if spoken else day_range
        days = say(advisory.start, advisory.end, today, language)
    values = {"days": days, "count": len(rainy), "season": ""}
    if name := advisory.evidence.get("season"):
        season = Season.objects.filter(name_en=name).order_by("zone").first()
        values["season"] = season.name_in(language) if season else name
    return fill(texts.get(Kind.STATEMENT, advisory.action, language), values)


def _confidence(texts: Texts, advisory: Advisory, language: str) -> str:
    """Says which chance is meant, so "no rain, high chance" can't be read the wrong way."""
    weather = "dry" if advisory.is_dry else "rain"
    return texts.get(Kind.WORD, f"{weather}_{advisory.confidence}", language)


def _capital(sentence: str) -> str:
    return sentence[:1].upper() + sentence[1:]


def _blockers(used: Iterable[MessageText]) -> list[str]:
    """Why this message can't go to real people yet."""
    used = {text.pk: text for text in used}.values()
    drafts = [str(text) for text in used if not text.is_reviewed]
    unapproved = [str(t) for t in used if t.kind == Kind.ACTION and not t.approved_by]
    found = []
    if drafts:
        found.append("Not checked by a speaker yet: " + ", ".join(sorted(drafts)))
    if unapproved:
        found.append("Advice not approved yet: " + ", ".join(sorted(unapproved)))
    return found


def is_official(woreda: Woreda, today: date) -> bool:
    """Whether the forecast in use came from EMI."""
    newest = ForecastDay.objects.latest_for(woreda, today).first()
    source = source_named(newest.source) if newest else None
    return bool(source and source.is_official)


def render(
    advisory: Advisory,
    woreda: Woreda,
    language: str,
    channel: str,
    today: date,
    official: bool,
    texts: Texts | None = None,
) -> Rendered:
    """One woreda's message, for SMS or a voice call."""
    texts = texts or Texts()
    texts.used = []
    spoken = channel == VOICE
    statement = _statement(texts, advisory, language, today, spoken)
    text = fill(
        texts.get(Kind.FRAME, channel, language),
        {
            "woreda": woreda.name_in(language),
            "statement": _capital(statement) if spoken else statement,
            "confidence": _confidence(texts, advisory, language),
            "action": texts.get(Kind.ACTION, advisory.action, language),
            "source": texts.get(
                Kind.WORD, f"{channel}_{'official' if official else 'demo'}", language
            ),
        },
    )
    if language == OROMO:
        text = plain(text)
    blockers = _blockers(texts.used)
    size = None
    if channel == SMS:
        size = measure(text)
        blockers += too_long(text, language)
    elif len(text.split()) > MOST_VOICE_WORDS:
        blockers.append(f"{len(text.split())} words is more than 30 seconds.")
    return Rendered(text, language, channel, size, blockers)


def too_long(text: str, language: str) -> list[str]:
    """A blocker when an SMS takes more parts than its language allows."""
    size, most = measure(text), MOST_PARTS[language]
    return [f"Too long: {size}. The most is {most} SMS."] if size.parts > most else []


def radio_script(
    zone: Zone, advisories: Mapping[Woreda, Advisory], language: str, today: date, official: bool
) -> Rendered:
    """A page to read out on local radio, with woredas that share a message grouped together."""
    texts = Texts()
    groups: dict[tuple[str, str, str], list[Woreda]] = {}
    for woreda, advisory in advisories.items():
        statement = _statement(texts, advisory, language, today, spoken=True)
        sure = _confidence(texts, advisory, language)
        groups.setdefault((advisory.action, statement, sure), []).append(woreda)
    lines = [
        fill(
            texts.get(Kind.FRAME, "radio_opening", language),
            {"zone": zone.name_in(language)},
        )
    ]
    for (action, statement, sure), woredas in groups.items():
        lines.append(
            fill(
                texts.get(Kind.FRAME, "radio_line", language),
                {
                    "woreda": join([w.name_in(language) for w in woredas], language),
                    "statement": statement,
                    "confidence": sure,
                    "action": texts.get(Kind.ACTION, action, language),
                },
            )
        )
    source = texts.get(Kind.WORD, f"voice_{'official' if official else 'demo'}", language)
    lines.append(fill(texts.get(Kind.FRAME, "radio_closing", language), {"source": source}))
    return Rendered("\n\n".join(lines), language, RADIO, blockers=_blockers(texts.used))
