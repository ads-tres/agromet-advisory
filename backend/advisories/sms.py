"""How long an SMS is, and how many parts it takes."""

from dataclasses import dataclass

from .languages import AMHARIC, OROMO

# The letters a phone can send in 7 bits. Anything else makes the whole message
# use 16 bits a letter, which leaves room for only 70.
BASIC = set(
    "@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?"
    "¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà"
)
DOUBLE = set("^{}\\[~]|€\f")  # these take two places

# One SMS in Afaan Oromo, up to two in Amharic.
MOST_PARTS = {AMHARIC: 2, OROMO: 1}

# A single curly apostrophe would cut the room from 160 letters to 70.
PLAIN = str.maketrans(
    {"’": "'", "‘": "'", "ʼ": "'", "`": "'", "“": '"', "”": '"', "–": "-", "—": "-"}
    | {"…": "...", "\u00a0": " "}
)


# The most letters a message may have, given the parts above.
LIMIT = {AMHARIC: 134, OROMO: 160}


@dataclass(frozen=True)
class SmsSize:
    letters: int
    parts: int
    special: str = ""  # letters that made a Latin-script message need 16 bits


def plain(text: str) -> str:
    """Replace typographic signs that would make a Latin-script SMS much shorter."""
    return " ".join(text.translate(PLAIN).split())


def measure(text: str) -> SmsSize:
    special = [letter for letter in text if letter not in BASIC and letter not in DOUBLE]
    if special:
        letters = len(text.encode("utf-16-be")) // 2
        single, each = 70, 67
    else:
        letters = sum(2 if letter in DOUBLE else 1 for letter in text)
        single, each = 160, 153
    parts = 1 if letters <= single else -(-letters // each)
    return SmsSize(letters, parts, "".join(dict.fromkeys(special)))


def describe(text: str, language: str) -> str:
    """For example "87 of 134 characters, 2 SMS"."""
    size = measure(text)
    return f"{size.letters} of {LIMIT[language]} characters, {size.parts} SMS"


def too_long(text: str, language: str) -> list[str]:
    """A reason not to send when an SMS takes more parts than its language allows."""
    size = measure(text)
    if size.parts <= MOST_PARTS[language]:
        return []
    if language == OROMO and size.special and size.letters <= LIMIT[OROMO]:
        return [f"Replace {size.special[:5]}: with it, only 70 characters fit in an SMS."]
    return [f"Too long: {describe(text, language)}."]
