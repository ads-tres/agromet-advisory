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


@dataclass(frozen=True)
class SmsSize:
    letters: int
    parts: int
    room: int  # how many letters fit in this many parts

    def __str__(self) -> str:
        return f"{self.letters} of {self.room} characters, {self.parts} SMS"


def plain(text: str) -> str:
    """Replace typographic signs that would make a Latin-script SMS much shorter."""
    return " ".join(text.translate(PLAIN).split())


def measure(text: str) -> SmsSize:
    if all(letter in BASIC or letter in DOUBLE for letter in text):
        letters = sum(2 if letter in DOUBLE else 1 for letter in text)
        single, each = 160, 153
    else:
        letters = len(text.encode("utf-16-be")) // 2
        single, each = 70, 67
    if letters <= single:
        return SmsSize(letters, 1, single)
    parts = -(-letters // each)
    return SmsSize(letters, parts, parts * each)
