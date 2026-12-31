"""How many farmers each week's message reached, and what they thought of it.

Only totals leave this file. A number from 1 to 4 is hidden, so that nobody
can be recognised in a small group.
"""

from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, fields
from datetime import date, timedelta

from django.db.models import Count, Q
from django.db.models.functions import TruncWeek

from advisories.models import Batch
from config.clock import monday_of
from farmers.models import Consent
from geo.models import Woreda
from messaging.models import OutboundMessage

SMALLEST_GROUP = 5
GROUPS = {"all": "Everyone", "women": "Women", "youth": "Young people"}

Status = OutboundMessage.Status
STEPS = {
    "sent": Q(sent_at__isnull=False),  # also the ones that failed afterwards
    "delivered": Q(status=Status.DELIVERED),
    "answered": Q(useful__isnull=False),
    "useful": Q(useful=True),
}


@dataclass
class Numbers:
    registered: int = 0
    sent: int = 0
    delivered: int = 0
    answered: int = 0
    useful: int = 0

    def __add__(self, other: "Numbers") -> "Numbers":
        return Numbers(*(getattr(self, f.name) + getattr(other, f.name) for f in fields(self)))

    def hidden(self) -> dict[str, int | None]:
        """The numbers as they may be shown. None means fewer than 5 people."""
        return {f.name: hide(getattr(self, f.name)) for f in fields(self)}


def hide(count: int) -> int | None:
    return None if 0 < count < SMALLEST_GROUP else count


Week = dict[int, dict[str, Numbers]]  # by woreda id, then by group


def weeks_until(day: date, count: int) -> list[date]:
    """The Mondays of the last `count` weeks, oldest first."""
    last = monday_of(day)
    return [last - timedelta(weeks=n) for n in reversed(range(count))]


def count_weeks(woredas: Iterable[Woreda], mondays: Sequence[date]) -> dict[date, Week]:
    """The numbers for every week, woreda and group.

    Only the weekly message counts, so that one message is one farmer. Alerts
    would count the same people twice.
    """
    ids = [woreda.pk for woreda in woredas]
    weeks = {day: {pk: {g: Numbers() for g in GROUPS} for pk in ids} for day in mondays}
    # Messages that were only ready on Wednesday still belong to their week.
    outbound = OutboundMessage.objects.annotate(week=TruncWeek("message__batch__day")).filter(
        message__batch__kind=Batch.Kind.WEEKLY, week__in=mondays, message__woreda__in=ids
    )
    members = {"all": Q(), "women": Q(gender="woman"), "youth": Q(is_youth=True)}
    counts = {
        f"{group}_{step}": Count("pk", filter=who & condition)
        for group, who in members.items()
        for step, condition in STEPS.items()
    }
    rows = outbound.values("week", "message__woreda").annotate(**counts).order_by()
    for row in rows:
        place = weeks[row["week"]][row["message__woreda"]]
        for group in GROUPS:
            for step in STEPS:
                setattr(place[group], step, row[f"{group}_{step}"])

    for day in mondays:
        for pk, group, count in _registered(ids, day + timedelta(days=6)):
            weeks[day][pk][group].registered = count
    return weeks


def _registered(ids: list[int], day: date) -> Iterable[tuple[int, str, int]]:
    """Farmers who had agreed, and not stopped, at the end of a day."""
    active = Consent.objects.filter(
        given_at__date__lte=day, farmer__household__kebele__woreda__in=ids
    ).exclude(withdrawn_at__date__lte=day)
    place = "farmer__household__kebele__woreda"
    rows = active.values(place).annotate(
        all=Count("farmer", distinct=True),
        women=Count("farmer", distinct=True, filter=Q(farmer__gender="woman")),
        youth=Count("farmer", distinct=True, filter=Q(farmer__is_youth=True)),
    )
    for row in rows.order_by():
        for group in GROUPS:
            yield row[place], group, row[group]


def total(week: Week) -> dict[str, Numbers]:
    """All woredas together."""
    together = defaultdict(Numbers)
    for groups in week.values():
        for group, numbers in groups.items():
            together[group] += numbers
    return {group: together[group] for group in GROUPS}
