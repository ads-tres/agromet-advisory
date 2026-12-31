"""Small charts as SVG: a week of rain beside its message, and numbers over the weeks."""

from collections.abc import Sequence
from datetime import date

from django.utils.html import format_html, format_html_join
from django.utils.safestring import SafeString

from climate.models import ForecastDay
from climate.summary import RAINY_DAY_MM

COLUMN, BASE, TALLEST = 28, 50, 34
FULL_MM = 30  # a bar this high fills the strip, unless the week has more
HEAVY_MM = 30


def rain_strip(
    days: Sequence[ForecastDay], start: date | None = None, end: date | None = None
) -> SafeString:
    """Bars for up to 7 days. The days the message speaks about are underlined."""
    days = list(days)[:7]
    if not days:
        return SafeString('<p class="none">No forecast</p>')
    top = max(FULL_MM, *(day.rain_mm for day in days))
    columns = []
    for number, day in enumerate(days):
        x, high = number * COLUMN, round(day.rain_mm / top * TALLEST, 1)
        rainy = day.rain_mm >= RAINY_DAY_MM
        bar = ""
        if rainy:
            bar = format_html(
                '<rect class="{}" x="{}" y="{}" width="18" height="{}"/>'
                '<text x="{}" y="{}">{}</text>',
                "heavy" if day.rain_mm > HEAVY_MM else "rain",
                x + 5,
                round(BASE - high, 1),
                high,
                x + 14,
                round(BASE - high - 3, 1),
                round(day.rain_mm),
            )
        about = start and end and start <= day.date <= end
        mark = format_html('<rect class="about" x="{}" y="67" width="24" height="3"/>', x + 2)
        columns.append(
            format_html(
                '{}<text class="day" x="{}" y="63">{}</text>{}',
                bar,
                x + 14,
                f"{day.date:%a}"[:2],
                mark if about else "",
            )
        )
    words = ", ".join(f"{day.date:%A} {day.rain_mm:.0f} mm" for day in days)
    return format_html(
        '<svg class="strip" viewBox="0 0 {} 71" role="img" aria-label="Rain forecast: {}">'
        '<path d="M0 {}.5H{}"/>{}</svg>',
        COLUMN * len(days),
        words,
        BASE,
        COLUMN * len(days),
        format_html_join("", "{}", ((column,) for column in columns)),
    )


def week_bars(title: str, values: Sequence[tuple[date, int | None]], top: int) -> SafeString:
    """Bars for one number over the weeks. Charts with the same top can be compared.

    A hidden number has no bar, because its height would give it away.
    """
    width, base, tallest = 26, 96, 74
    columns = []
    for number, (week, value) in enumerate(values):
        x, high = number * width, round((value or 0) / max(top, 1) * tallest, 1)
        shown = "under 5" if value is None else str(value)
        columns.append(
            format_html(
                '<g class="week"><title>Week of {}: {}</title>'
                '<rect class="touch" x="{}" y="14" width="{}" height="{}"/>'
                '<rect class="rain" x="{}" y="{}" width="16" height="{}"/></g>',
                f"{week.day} {week:%B}",
                shown,
                x,
                width,
                base - 14,
                x + 5,
                round(base - high, 1),
                high,
            )
        )
    first, last = values[0][0], values[-1][0]
    end = len(values) * width
    newest = values[-1][1]
    words = ", ".join(f"{week:%d %b} {'under 5' if v is None else v}" for week, v in values)
    return format_html(
        '<figure class="weeks"><figcaption>{}</figcaption>'
        '<svg viewBox="0 0 {} 114" role="img" aria-label="{}: {}">'
        '<path d="M0 {}.5H{}"/>{}<text x="{}" y="{}" text-anchor="end">{}</text>'
        '<text x="0" y="110">{}</text><text x="{}" y="110" text-anchor="end">{}</text></svg>'
        "</figure>",
        title,
        end,
        title,
        words,
        base,
        end,
        format_html_join("", "{}", ((column,) for column in columns)),
        end - 3,
        round(base - (newest or 0) / max(top, 1) * tallest - 5, 1),
        "under 5" if newest is None else newest,
        f"{first.day} {first:%b}",
        end,
        f"{last.day} {last:%b}",
    )
