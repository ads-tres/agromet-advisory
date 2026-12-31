"""Totals for ministry systems. Nothing here is about one farmer or one woreda."""

from datetime import date
from typing import Annotated

from django.conf import settings
from django.utils.crypto import constant_time_compare
from ninja import Query, Router, Schema
from ninja.security import APIKeyHeader

from config.clock import today
from geo.models import Woreda

from . import reach


class ReachKey(APIKeyHeader):
    param_name = "X-API-Key"

    def authenticate(self, request, key):
        expected = settings.REACH_API_KEY
        return "reach" if expected and constant_time_compare(key or "", expected) else None


router = Router(tags=["reach"], auth=ReachKey())


class NumbersOut(Schema):
    registered: int | None
    sent: int | None
    delivered: int | None
    answered: int | None
    useful: int | None


class WeekOut(Schema):
    week_from: date
    everyone: NumbersOut
    women: NumbersOut
    young_people: NumbersOut


class ReachOut(Schema):
    woredas: int
    hidden_below: int
    is_demo: bool
    weeks: list[WeekOut]


@router.get("/reach", response=ReachOut)
def get_reach(request, weeks: Annotated[int, Query(ge=1, le=53)] = 12):
    """How many farmers the weekly message reached. A null is a group too small to show."""
    woredas = list(Woreda.objects.for_farmers())
    mondays = reach.weeks_until(today(), weeks)
    counted = reach.count_weeks(woredas, mondays)
    totals = {day: reach.total(counted[day]) for day in mondays}
    return {
        "woredas": len(woredas),
        "hidden_below": reach.SMALLEST_GROUP,
        "is_demo": settings.DEMO_MODE,
        "weeks": [
            {
                "week_from": day,
                "everyone": totals[day]["all"].hidden(),
                "women": totals[day]["women"].hidden(),
                "young_people": totals[day]["youth"].hidden(),
            }
            for day in mondays
        ],
    }
