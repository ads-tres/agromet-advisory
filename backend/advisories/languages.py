"""Days, months and dates in Amharic and Afaan Oromo.

Farmers use the Ethiopian calendar, so dates are converted to it.
"""

from collections.abc import Sequence
from datetime import date, timedelta

AMHARIC, OROMO = "am", "om"
LANGUAGES = {AMHARIC: "Amharic", OROMO: "Afaan Oromo"}

# Monday first, like date.weekday()
WEEKDAYS = {
    AMHARIC: ["ሰኞ", "ማክሰኞ", "ረቡዕ", "ሐሙስ", "ዓርብ", "ቅዳሜ", "እሑድ"],
    OROMO: ["Wiixata", "Kibxata", "Roobii", "Kamisa", "Jimaata", "Sanbata", "Dilbata"],
}
# Meskerem first. The thirteenth month has 5 or 6 days.
MONTHS = {
    AMHARIC: [
        *("መስከረም", "ጥቅምት", "ኅዳር", "ታኅሣሥ", "ጥር", "የካቲት", "መጋቢት"),
        *("ሚያዝያ", "ግንቦት", "ሰኔ", "ሐምሌ", "ነሐሴ", "ጳጉሜን"),
    ],
    OROMO: [
        *("Fulbaana", "Onkololeessa", "Sadaasa", "Muddee", "Amajjii", "Guraandhala"),
        *("Bitootessa", "Eebila", "Caamsaa", "Waxabajjii", "Adoolessa", "Hagayya", "Qaammee"),
    ],
}

# The months as they're written in English, for the dashboard.
ENGLISH_MONTHS = [
    *("Meskerem", "Tikimt", "Hidar", "Tahsas", "Tir", "Yekatit", "Megabit"),
    *("Miyazya", "Ginbot", "Sene", "Hamle", "Nehase", "Pagume"),
]


def ethiopian(day: date) -> tuple[int, int, int]:
    """(year, month, day) in the Ethiopian calendar."""
    # Days since the start of the era, counted in blocks of four years (1,461 days).
    days = day.toordinal() + 1721425 - 1723856
    blocks, rest = divmod(days, 1461)
    in_year = rest % 365 + 365 * (rest // 1460)
    year = 4 * blocks + rest // 365 - rest // 1460
    return year, in_year // 30 + 1, in_year % 30 + 1


def month_day(day: date, language: str) -> str:
    """For example "ሰኔ 15" or "Waxabajjii 15"."""
    _, month, number = ethiopian(day)
    return f"{MONTHS[language][month - 1]} {number}"


def weekday(day: date, language: str) -> str:
    return WEEKDAYS[language][day.weekday()]


def day_range(start: date, end: date, today: date, language: str) -> str:
    """Days in the fewest words, for an SMS.

    Days of the week when everything is within the next 7 days, otherwise
    "until" with a date. A range that has already begun starts from today.
    """
    start = max(start, today)
    first = weekday(start, language)
    if start >= end:
        return first
    if end <= today + timedelta(days=6):
        last = weekday(end, language)
        return f"ከ{first} እስከ {last}" if language == AMHARIC else f"{first}-{last}"
    last = month_day(end, language)
    if start == today:
        return f"እስከ {last}" if language == AMHARIC else f"hanga {last}"
    return f"ከ{first} እስከ {last}" if language == AMHARIC else f"{first} hanga {last}"


def long_day_range(start: date, end: date, today: date, language: str) -> str:
    """Days with their dates, for reading aloud."""
    start = max(start, today)
    first = f"{weekday(start, language)} {month_day(start, language)}"
    if start >= end:
        return first
    last = f"{weekday(end, language)} {month_day(end, language)}"
    return f"ከ{first} እስከ {last}" if language == AMHARIC else f"{first} irraa hanga {last}tti"


def join(words: Sequence[str], language: str) -> str:
    """A list with "and" before the last word."""
    if len(words) < 2:
        return "".join(words)
    comma, last = ("፣ ", " እና ") if language == AMHARIC else (", ", " fi ")
    return comma.join(words[:-1]) + last + words[-1]


def english_ethiopian_range(start: date, end: date) -> str:
    """For example "15 to 21 Sene 2018"."""
    year, month, day = ethiopian(start)
    last_year, last_month, last_day = ethiopian(end)
    last = f"{last_day} {ENGLISH_MONTHS[last_month - 1]} {last_year}"
    if start == end:
        return last
    first = str(day)
    if (month, year) != (last_month, last_year):
        first += f" {ENGLISH_MONTHS[month - 1]}"
    if year != last_year:
        first += f" {year}"
    return f"{first} to {last}"
