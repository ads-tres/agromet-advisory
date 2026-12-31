"""One function per product. Each says what it found and why."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import mean

from .types import Advisory, Confidence, Day, Finding, Product, Season, Stage, Thresholds, Weather


def evaluate(weather: Weather, limits: Thresholds) -> list[Finding]:
    """Run every rule, most serious product first."""
    if not weather.next_days(1):
        return [Finding(product, "There is no up-to-date forecast.") for product in Product]
    return [
        heavy_rain(weather, limits),
        rain_onset(weather, limits),
        dry_spell(weather, limits),
        harvest_window(weather, limits),
        weekly_outlook(weather, limits),
    ]


# --- Shared pieces ---------------------------------------------------------------------


def confidence(chances: Iterable[int | None], limits: Thresholds) -> Confidence:
    """A plain word for the average chance. Without any chances, the most careful word."""
    known = [chance for chance in chances if chance is not None]
    average = mean(known) if known else 0
    if average >= limits.very_likely_from_percent:
        return Confidence.VERY_LIKELY
    if average >= limits.likely_from_percent:
        return Confidence.LIKELY
    return Confidence.POSSIBLE


def dry_chances(days: Iterable[Day]) -> list[int | None]:
    return [None if day.chance is None else 100 - day.chance for day in days]


def dry_runs(days: list[Day], limits: Thresholds) -> list[list[Day]]:
    """Every stretch of days in a row without a rainy day."""
    runs: list[list[Day]] = []
    current: list[Day] = []
    for day in days:
        if day.rain_mm < limits.rainy_day_mm:
            current.append(day)
        elif current:
            runs.append(current)
            current = []
    return runs + [current] if current else runs


def _last_day(weather: Weather, lookahead_days: int) -> date:
    return weather.today + timedelta(days=lookahead_days - 1)


def _days(count: int, kind: str = "") -> str:
    return f"{count} {kind}{'day' if count == 1 else 'days'}"


def _dates(start: date, end: date) -> str:
    return f"{start:%d %b}" if start == end else f"{start:%d %b} to {end:%d %b}"


# --- Heavy rain ------------------------------------------------------------------------


def heavy_rain(weather: Weather, limits: Thresholds) -> Finding:
    days = weather.next_days(limits.heavy_rain_lookahead_days)
    heavy = [day for day in days if day.rain_mm > limits.heavy_rain_mm]
    if not heavy:
        most = max(day.rain_mm for day in days)
        return Finding(
            Product.HEAVY_RAIN,
            f"No day above {limits.heavy_rain_mm:g} mm in the next {_days(len(days))}. "
            f"The most is {most:g} mm.",
        )
    spell = [heavy[0]]
    for day in heavy[1:]:
        if day.date - spell[-1].date == timedelta(days=1):
            spell.append(day)
    most = max(day.rain_mm for day in spell)
    start, end = spell[0].date, spell[-1].date
    return Finding(
        Product.HEAVY_RAIN,
        f"{most:g} mm in a day is forecast for {_dates(start, end)}, "
        f"above {limits.heavy_rain_mm:g} mm.",
        Advisory(
            Product.HEAVY_RAIN,
            start,
            end,
            confidence((day.chance for day in spell), limits),
            "heavy_rain",
            {"most_mm": most, "limit_mm": limits.heavy_rain_mm},
        ),
    )


# --- Start of the rains ----------------------------------------------------------------


@dataclass(frozen=True)
class Start:
    first: date
    last: date
    total_mm: float
    rainy_days: int
    checked_days: int  # how many of the following days are known
    dry_after: int  # longest dry stretch among them

    def is_false(self, limits: Thresholds) -> bool:
        return self.dry_after > limits.onset_max_dry_days


def rainy_season(weather: Weather, limits: Thresholds) -> Season | None:
    """The rainy season we're in, or one that starts within the lookahead."""
    soon = _last_day(weather, limits.onset_lookahead_days)
    return next(
        (s for s in weather.seasons if s.is_rainy and s.start <= soon and s.end >= weather.today),
        None,
    )


def find_starts(weather: Weather, season: Season, limits: Thresholds) -> list[Start]:
    """Every wet spell since the season began that could be the start of the rains.

    Stops at the first real one. The ones before it were false starts.
    """
    starts = []
    day = season.start
    last_start = _last_day(weather, limits.onset_lookahead_days)
    while day <= min(last_start, season.end):
        spell = [weather.rain_on(day + timedelta(days=n)) for n in range(limits.onset_days)]
        known = [mm for mm in spell if mm is not None]
        rainy = sum(mm >= limits.rainy_day_mm for mm in known)
        if (
            len(known) == limits.onset_days
            and known[0] >= limits.rainy_day_mm
            and sum(known) >= limits.onset_total_mm
            and rainy >= limits.onset_rainy_days
        ):
            last = day + timedelta(days=limits.onset_days - 1)
            start = Start(day, last, sum(known), rainy, *_dryness_after(weather, last, limits))
            starts.append(start)
            if not start.is_false(limits):
                return starts
            day = last
        day += timedelta(days=1)
    return starts


def _dryness_after(weather: Weather, last: date, limits: Thresholds) -> tuple[int, int]:
    """(days known, longest dry stretch) in the period after a wet spell."""
    checked = longest = current = 0
    for number in range(1, limits.onset_check_days + 1):
        mm = weather.rain_on(last + timedelta(days=number))
        if mm is None:
            break
        checked += 1
        current = current + 1 if mm < limits.rainy_day_mm else 0
        longest = max(longest, current)
    return checked, longest


def rain_onset(weather: Weather, limits: Thresholds) -> Finding:
    product = Product.RAIN_ONSET
    season = rainy_season(weather, limits)
    if season is None:
        return Finding(product, "This isn't a rainy season.")
    elapsed = max((weather.today - season.start).days, 0)
    known = sum(season.start <= day < weather.today for day in weather.past)
    if elapsed and known / elapsed * 100 < limits.min_known_percent:
        return Finding(
            product,
            f"Rain is known for only {known} of the {elapsed} days since {season.name} began, "
            "so the start can't be judged.",
        )
    starts = find_starts(weather, season, limits)
    if not starts:
        return Finding(
            product,
            f"No {limits.onset_days} days with {limits.onset_total_mm:g} mm on at least "
            f"{limits.onset_rainy_days} days since {season.name} began, or ahead.",
        )
    start = starts[-1]
    if start.last < weather.today:
        what = "a false start" if start.is_false(limits) else f"when {season.name} rains began"
        return Finding(product, f"{_dates(start.first, start.last)} was {what}. Nothing new ahead.")

    false = start.is_false(limits)
    rainy = [
        day
        for number in range(limits.onset_days)
        if (day := weather.ahead.get(start.first + timedelta(days=number)))
        and day.rain_mm >= limits.rainy_day_mm
    ]
    planting = weather.crops_at(
        Stage.PLANTING, start.first, start.last + timedelta(days=limits.onset_lookahead_days)
    )
    reason = (
        f"{start.total_mm:g} mm on {_days(start.rainy_days, 'rainy ')}, "
        f"{_dates(start.first, start.last)}. Longest dry stretch in the "
        f"{_days(start.checked_days)} known after that: {_days(start.dry_after)}"
    )
    return Finding(
        product,
        reason + (", so this looks like a false start." if false else "."),
        Advisory(
            product,
            start.first,
            start.last,
            confidence((day.chance for day in rainy), limits),
            "rain_onset_wait" if false else "rain_onset",
            {
                "season": season.name,
                "total_mm": round(start.total_mm, 1),
                "rainy_days": start.rainy_days,
                "checked_days": start.checked_days,
                "dry_days_after": start.dry_after,
                "crops": planting,
            },
        ),
    )


# --- Dry spell -------------------------------------------------------------------------


def dry_spell(weather: Weather, limits: Thresholds) -> Finding:
    product = Product.DRY_SPELL
    days = weather.next_days(len(weather.forecast))
    latest_start = _last_day(weather, limits.dry_spell_lookahead_days)
    runs = [run for run in dry_runs(days, limits) if run[0].date <= latest_start]
    longest = max(runs, key=len, default=[])
    if len(longest) < limits.dry_spell_days:
        return Finding(
            product,
            f"The longest dry stretch ahead is {_days(len(longest))}, "
            f"fewer than {limits.dry_spell_days}.",
        )
    start, end = longest[0].date, longest[-1].date
    if not any(s.is_rainy and s.start <= start <= s.end for s in weather.seasons):
        return Finding(product, f"{len(longest)} dry days ahead, but this isn't a rainy season.")
    crops = weather.crops_at(Stage.GROWING, start, end)
    if weather.crops and not crops:
        return Finding(product, f"{len(longest)} dry days ahead, but no crop is growing then.")

    dry_before = 0
    if start == weather.today:
        day = weather.today - timedelta(days=1)
        while (mm := weather.past.get(day)) is not None and mm < limits.rainy_day_mm:
            dry_before += 1
            day -= timedelta(days=1)
    before = f", after {_days(dry_before, 'dry ')} already" if dry_before else ""
    return Finding(
        product,
        f"{len(longest)} dry days in a row, {_dates(start, end)}{before}.",
        Advisory(
            product,
            start,
            end,
            confidence(dry_chances(longest), limits),
            "dry_spell",
            {
                "dry_days": len(longest),
                "dry_days_before": dry_before,
                "may_last_longer": longest[-1] is days[-1],
                "crops": crops,
            },
        ),
    )


# --- Harvest window --------------------------------------------------------------------


def harvest_window(weather: Weather, limits: Thresholds) -> Finding:
    product = Product.HARVEST_WINDOW
    days = weather.next_days(len(weather.forecast))
    latest_start = _last_day(weather, limits.harvest_lookahead_days)
    windows = [window for window in weather.crops if window.stage == Stage.HARVEST]
    near = [w for w in windows if w.start <= days[-1].date and w.end >= weather.today]
    if not near:
        return Finding(product, "No crop is due for harvest now.")
    for run in dry_runs(days, limits):
        if run[0].date > latest_start:
            break
        fits = {}
        for window in near:
            inside = [day for day in run if window.start <= day.date <= window.end]
            if len(inside) >= limits.harvest_dry_days:
                fits[window.crop] = inside
        if fits:
            longest = max(fits.values(), key=len)
            start, end = longest[0].date, longest[-1].date
            return Finding(
                product,
                f"{len(longest)} dry days in a row, {_dates(start, end)}, "
                f"while it's harvest time for {', '.join(fits)}.",
                Advisory(
                    product,
                    start,
                    end,
                    confidence(dry_chances(longest), limits),
                    "harvest_window",
                    {"dry_days": len(longest), "crops": list(fits)},
                ),
            )
    return Finding(
        product,
        f"No {limits.harvest_dry_days} dry days in a row for harvesting "
        f"{', '.join(sorted({w.crop for w in near}))}.",
    )


# --- Weekly outlook --------------------------------------------------------------------


def weekly_outlook(weather: Weather, limits: Thresholds) -> Finding:
    product = Product.WEEKLY_OUTLOOK
    week = weather.next_days(7)
    if len(week) < 7:
        return Finding(product, f"The forecast covers only {len(week)} of the next 7 days.")
    rainy = [day for day in week if day.rain_mm >= limits.rainy_day_mm]
    total = sum(day.rain_mm for day in week)
    wettest = max(week, key=lambda day: day.rain_mm)
    longest_dry = max(dry_runs(week, limits), key=len, default=[])

    usual = weather.usual_rain(week[0].date, week[-1].date)
    compared = None
    if usual is not None and usual >= limits.compare_from_week_mm:
        percent = total / usual * 100
        if percent < limits.drier_below_percent:
            compared = "drier"
        elif percent > limits.wetter_above_percent:
            compared = "wetter"
        else:
            compared = "usual"

    if len(rainy) <= limits.dry_week_up_to_days:
        kind = "dry"
    elif len(rainy) >= limits.wet_week_from_days:
        kind = "wet"
    else:
        kind = "mixed"
    chances = [day.chance for day in rainy] if kind != "dry" else dry_chances(week)
    comparison = f", {usual:.0f} mm is usual" if compared else ""
    return Finding(
        product,
        f"{total:.0f} mm on {_days(len(rainy), 'rainy ')}{comparison}.",
        Advisory(
            product,
            week[0].date,
            week[-1].date,
            confidence(chances, limits),
            f"outlook_{kind}",
            {
                "total_mm": round(total, 1),
                "rainy_dates": [day.date.isoformat() for day in rainy],
                "wettest_date": wettest.date.isoformat() if rainy else None,
                "wettest_mm": wettest.rain_mm if rainy else None,
                "longest_dry_days": len(longest_dry),
                "compared": compared,
            },
        ),
    )
