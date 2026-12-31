"""Which advisories become messages, so that farmers aren't sent too many."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from .types import Advisory, Product

# Most serious first. On a weekly day the first of these is sent, and only that one.
ORDER = [
    Product.HEAVY_RAIN,
    Product.RAIN_ONSET,
    Product.DRY_SPELL,
    Product.HARVEST_WINDOW,
    Product.WEEKLY_OUTLOOK,
]


@dataclass(frozen=True)
class Sent:
    """A message that already went out to the woreda."""

    product: Product
    sent_on: date
    start: date
    end: date
    is_urgent: bool


def choose(
    advisories: Iterable[Advisory], today: date, is_weekly_day: bool, sent: Iterable[Sent] = ()
) -> list[Advisory]:
    """At most one weekly message on the weekly day, and one urgent alert a day.

    An alert isn't repeated for days that an earlier alert already covered.
    """
    ordered = sorted(advisories, key=lambda advisory: ORDER.index(advisory.product))
    sent = list(sent)
    chosen = []

    if not any(s.is_urgent and s.sent_on == today for s in sent):
        for advisory in ordered:
            covered = any(
                s.is_urgent
                and s.product == advisory.product
                and s.start <= advisory.start
                and s.end >= advisory.end
                for s in sent
            )
            if advisory.is_urgent and not covered:
                chosen.append(advisory)
                break

    if is_weekly_day and not any(not s.is_urgent and s.sent_on == today for s in sent):
        weekly = next((a for a in ordered if not a.is_urgent), None)
        if weekly:
            chosen.append(weekly)
    return chosen
