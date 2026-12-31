from datetime import date

from django import template

from advisories.languages import english_ethiopian_range
from dashboard.charts import rain_strip

register = template.Library()


@register.simple_tag
def strip(forecasts, message):
    """The rain strip of a message, from forecasts by woreda."""
    return rain_strip(forecasts.get(message.woreda_id, []), message.start, message.end)


@register.simple_tag
def days(start: date, end: date | None = None) -> str:
    """For example "22 to 28 June 2026"."""
    if end is None or start == end:
        return f"{start.day} {start:%B %Y}"
    if (start.month, start.year) == (end.month, end.year):
        return f"{start.day} to {end.day} {end:%B %Y}"
    if start.year == end.year:
        return f"{start.day} {start:%B} to {end.day} {end:%B %Y}"
    return f"{start.day} {start:%B %Y} to {end.day} {end:%B %Y}"


@register.simple_tag
def ethiopian_days(start: date, end: date | None = None) -> str:
    """The same days in the Ethiopian calendar, for example "15 to 21 Sene 2018"."""
    return english_ethiopian_range(start, end or start)
