"""The rule engine: every rule just below, at and just above its limit, and with gaps."""

from dataclasses import replace
from datetime import date, timedelta

import pytest

from advisories.engine import (
    Confidence,
    CropWindow,
    Day,
    Product,
    Season,
    Stage,
    Thresholds,
    Weather,
    evaluate,
)
from advisories.engine.calendar import YearlyPeriod
from advisories.engine.limits import Sent, choose
from advisories.engine.rules import confidence

LIMITS = Thresholds(
    rainy_day_mm=1,
    heavy_rain_mm=30,
    heavy_rain_lookahead_days=5,
    onset_total_mm=20,
    onset_days=5,
    onset_rainy_days=3,
    onset_max_dry_days=7,
    onset_check_days=21,
    onset_lookahead_days=7,
    dry_spell_days=7,
    dry_spell_lookahead_days=7,
    harvest_dry_days=5,
    harvest_lookahead_days=7,
    wet_week_from_days=4,
    dry_week_up_to_days=1,
    drier_below_percent=75,
    wetter_above_percent=125,
    compare_from_week_mm=2.5,
    likely_from_percent=60,
    very_likely_from_percent=80,
    min_known_percent=80,
)
TODAY = date(2026, 6, 22)
KIREMT = Season("Kiremt", date(2026, 6, 1), date(2026, 9, 30), is_rainy=True)
BEGA = Season("Bega", date(2026, 10, 1), date(2027, 1, 31), is_rainy=False)
GROWING = CropWindow("Maize", Stage.GROWING, date(2026, 5, 15), date(2026, 9, 30))


def on(days_from_today: int) -> date:
    return TODAY + timedelta(days=days_from_today)


def weather(ahead, past=None, chance=70, **details) -> Weather:
    """Rain from today on, and measured rain up to yesterday. Left out: dry since 1 June."""
    past = [0] * 21 if past is None else past
    return Weather(
        today=TODAY,
        past={on(n - len(past)): mm for n, mm in enumerate(past) if mm is not None},
        forecast=tuple(Day(on(n), mm, chance) for n, mm in enumerate(ahead) if mm is not None),
        usual=details.pop("usual", {}),
        seasons=details.pop("seasons", (KIREMT,)),
        crops=details.pop("crops", ()),
    )


def run(product: Product, *args, **details):
    findings = evaluate(weather(*args, **details), LIMITS)
    return next(finding for finding in findings if finding.product == product)


def advisory(product: Product, *args, **details):
    return run(product, *args, **details).advisory


# --- Heavy rain ------------------------------------------------------------------------


@pytest.mark.parametrize(("mm", "fires"), [(29.9, False), (30, False), (30.1, True)])
def test_heavy_rain_is_more_than_30_mm(mm, fires):
    found = advisory(Product.HEAVY_RAIN, [0, 0, mm, 0, 0, 0, 0])
    assert (found is not None) == fires
    if fires:
        assert (found.start, found.end, found.is_urgent) == (on(2), on(2), True)
        assert found.evidence["most_mm"] == mm


@pytest.mark.parametrize(("day", "fires"), [(4, True), (5, False)])
def test_heavy_rain_looks_five_days_ahead(day, fires):
    ahead = [0] * 10
    ahead[day] = 50
    assert (advisory(Product.HEAVY_RAIN, ahead) is not None) == fires


def test_heavy_rain_joins_days_in_a_row_only():
    joined = advisory(Product.HEAVY_RAIN, [0, 35, 60, 0, 0])
    assert (joined.start, joined.end, joined.evidence["most_mm"]) == (on(1), on(2), 60)
    apart = advisory(Product.HEAVY_RAIN, [35, 0, 60, 0, 0])
    assert (apart.start, apart.end) == (on(0), on(0))


# --- Start of the rains ----------------------------------------------------------------

AFTER = [5, 0, 5, 0, 5, 0, 5, 0, 5, 0, 5]  # no dry spell later on


@pytest.mark.parametrize(
    ("spell", "fires"),
    [
        ([10, 0, 5, 4.9, 0], False),  # 19.9 mm
        ([10, 0, 5, 5, 0], True),  # 20 mm
        ([10, 0, 5, 5.1, 0], True),
        ([10, 0, 0, 10, 0], False),  # only 2 rainy days
        ([10, 0, 9.1, 0.9, 0], False),  # the third day is under 1 mm
        ([10, 0, 9, 1, 0], True),
    ],
)
def test_rains_start_with_20_mm_on_3_of_5_days(spell, fires):
    # Nothing but dry days later, so that only this spell can count. The 7 known dry
    # days after it are still allowed.
    found = advisory(Product.RAIN_ONSET, spell + [0] * 7)
    assert (found is not None) == fires
    if fires:
        assert (found.start, found.end, found.action) == (on(0), on(4), "rain_onset")


@pytest.mark.parametrize(
    ("dry_days", "action"), [(6, "rain_onset"), (7, "rain_onset"), (8, "rain_onset_wait")]
)
def test_a_long_dry_stretch_after_makes_it_a_false_start(dry_days, action):
    found = advisory(Product.RAIN_ONSET, [10, 10, 5, 1, 1] + [0] * dry_days + [5])
    assert found.action == action
    assert found.evidence["dry_days_after"] == dry_days


@pytest.mark.parametrize(("first_day", "fires"), [(0, True), (6, True), (7, False)])
def test_start_of_rains_looks_a_week_ahead(first_day, fires):
    ahead = [0] * first_day + [8, 8, 8, 1, 1] + AFTER
    found = advisory(Product.RAIN_ONSET, ahead)
    assert (found is not None) == fires
    if fires:
        assert found.start == on(first_day)


def test_nothing_new_when_the_rains_already_began():
    past = [0, 8, 8, 8, 1, 1] + [3, 0, 0] * 5
    found = run(Product.RAIN_ONSET, [8, 8, 8, 1, 1] + AFTER, past=past)
    assert found.advisory is None
    assert "when Kiremt rains began" in found.reason


def test_a_real_start_is_found_after_a_false_one():
    past = [8, 8, 8, 1, 1] + [0] * 16
    found = advisory(Product.RAIN_ONSET, [0, 8, 8, 8, 1, 1] + AFTER, past=past)
    assert (found.action, found.start) == ("rain_onset", on(1))


def test_a_start_that_is_under_way_counts_measured_rain():
    past = [0] * 19 + [9, 9]
    found = advisory(Product.RAIN_ONSET, [4, 0, 0] + AFTER, past=past)
    assert (found.start, found.end) == (on(-2), on(2))
    assert found.evidence["total_mm"] == 22


@pytest.mark.parametrize(("unknown", "fires"), [(4, True), (5, False)])
def test_start_is_not_judged_when_too_many_days_are_unknown(unknown, fires):
    # 17 of 21 days known is 81%, 16 of 21 is 76%. The limit is 80%.
    past = [None] * unknown + [0] * (21 - unknown)
    found = run(Product.RAIN_ONSET, [8, 8, 8, 1, 1] + AFTER, past=past)
    assert (found.advisory is not None) == fires
    if not fires:
        assert "can't be judged" in found.reason


def test_no_start_of_rains_outside_a_rainy_season():
    found = run(Product.RAIN_ONSET, [8, 8, 8, 1, 1] + AFTER, seasons=(BEGA,))
    assert found.advisory is None


def test_start_names_the_crops_that_can_be_planted():
    crops = (
        CropWindow("Wheat", Stage.PLANTING, date(2026, 6, 20), date(2026, 7, 20)),
        CropWindow("Chickpea", Stage.PLANTING, date(2026, 8, 25), date(2026, 9, 20)),
    )
    found = advisory(Product.RAIN_ONSET, [8, 8, 8, 1, 1] + AFTER, crops=crops)
    assert found.evidence["crops"] == ["Wheat"]


# --- Dry spell -------------------------------------------------------------------------


@pytest.mark.parametrize(("dry_days", "fires"), [(6, False), (7, True), (8, True)])
def test_a_dry_spell_is_seven_days(dry_days, fires):
    found = advisory(Product.DRY_SPELL, [0] * dry_days + [5, 5], past=[5] * 21)
    assert (found is not None) == fires
    if fires:
        assert (found.start, found.end) == (on(0), on(dry_days - 1))
        assert found.evidence["may_last_longer"] is False


@pytest.mark.parametrize(("mm", "fires"), [(0.9, True), (1, False)])
def test_a_day_under_1_mm_counts_as_dry(mm, fires):
    assert (advisory(Product.DRY_SPELL, [0, 0, 0, mm, 0, 0, 0, 5]) is not None) == fires


@pytest.mark.parametrize(("first_day", "fires"), [(6, True), (7, False)])
def test_a_dry_spell_must_begin_within_a_week(first_day, fires):
    found = advisory(Product.DRY_SPELL, [5] * first_day + [0] * 7)
    assert (found is not None) == fires


def test_dry_spell_counts_the_dry_days_before_and_may_go_on():
    found = advisory(Product.DRY_SPELL, [0] * 16, past=[5] * 18 + [0, 0.5, 0], chance=10)
    assert found.evidence["dry_days_before"] == 3
    assert found.evidence["may_last_longer"] is True
    assert found.confidence == Confidence.VERY_LIKELY


@pytest.mark.parametrize(
    ("details", "fires"),
    [
        ({"crops": (GROWING,)}, True),
        ({"crops": (replace(GROWING, stage=Stage.HARVEST),)}, False),
        ({"crops": (replace(GROWING, end=on(-1)),)}, False),
        ({"seasons": (BEGA,), "crops": (GROWING,)}, False),
        ({"seasons": ()}, False),
    ],
)
def test_dry_spell_only_matters_while_crops_grow_in_a_rainy_season(details, fires):
    assert (advisory(Product.DRY_SPELL, [0] * 9, **details) is not None) == fires


# --- Harvest window --------------------------------------------------------------------

HARVEST = CropWindow("Teff", Stage.HARVEST, on(-10), on(30))


@pytest.mark.parametrize(("dry_days", "fires"), [(4, False), (5, True), (6, True)])
def test_harvest_needs_five_dry_days(dry_days, fires):
    found = advisory(Product.HARVEST_WINDOW, [5] + [0] * dry_days + [5], crops=(HARVEST,))
    assert (found is not None) == fires
    if fires:
        assert (found.start, found.end) == (on(1), on(dry_days))
        assert found.evidence["crops"] == ["Teff"]


@pytest.mark.parametrize(("first_day", "fires"), [(6, True), (7, False)])
def test_harvest_looks_a_week_ahead(first_day, fires):
    found = advisory(Product.HARVEST_WINDOW, [5] * first_day + [0] * 5, crops=(HARVEST,))
    assert (found is not None) == fires


@pytest.mark.parametrize(("starts_on", "fires"), [(5, True), (6, False)])
def test_only_days_inside_the_harvest_time_count(starts_on, fires):
    crop = replace(HARVEST, start=on(starts_on))
    found = advisory(Product.HARVEST_WINDOW, [0] * 10, crops=(crop,))
    assert (found is not None) == fires


def test_no_harvest_message_without_a_harvest():
    assert advisory(Product.HARVEST_WINDOW, [0] * 10, crops=(GROWING,)) is None


# --- Weekly outlook --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("rainy_days", "action"),
    [
        (0, "outlook_dry"),
        (1, "outlook_dry"),
        (2, "outlook_mixed"),
        (3, "outlook_mixed"),
        (4, "outlook_wet"),
        (7, "outlook_wet"),
    ],
)
def test_outlook_by_number_of_rainy_days(rainy_days, action):
    found = advisory(Product.WEEKLY_OUTLOOK, [2] * rainy_days + [0] * (7 - rainy_days))
    assert found.action == action
    assert len(found.evidence["rainy_dates"]) == rainy_days
    assert (found.start, found.end) == (on(0), on(6))


@pytest.mark.parametrize(
    ("total", "compared"),
    [(14.9, "drier"), (15, "usual"), (20, "usual"), (25, "usual"), (25.1, "wetter")],
)
def test_outlook_compares_with_usual_rain(total, compared):
    # 22 to 28 June is in the last part of the month: 10 days, so 7 of them get 20 mm.
    usual = {(6, 3): 200 / 7}
    found = advisory(Product.WEEKLY_OUTLOOK, [total, 0, 0, 0, 0, 0, 0], usual=usual)
    assert found.evidence["compared"] == compared


@pytest.mark.parametrize(("weekly", "compared"), [(2.4, None), (2.5, "wetter")])
def test_no_comparison_when_almost_no_rain_is_usual(weekly, compared):
    usual = {(6, 3): weekly * 10 / 7 + 1e-9}
    found = advisory(Product.WEEKLY_OUTLOOK, [9, 0, 0, 0, 0, 0, 0], usual=usual)
    assert found.evidence["compared"] == compared


def test_outlook_names_the_wettest_day():
    found = advisory(Product.WEEKLY_OUTLOOK, [0, 3, 0, 0, 12, 0, 1])
    assert found.evidence["wettest_date"] == on(4).isoformat()
    assert found.evidence["longest_dry_days"] == 2


@pytest.mark.parametrize("ahead", [[2] * 6, [2, 2, None, 2, 2, 2, 2, 2]])
def test_no_outlook_with_a_gap_in_the_week(ahead):
    found = run(Product.WEEKLY_OUTLOOK, ahead)
    assert found.advisory is None
    assert "covers only" in found.reason


# --- Confidence and missing data -------------------------------------------------------


@pytest.mark.parametrize(
    ("chances", "word"),
    [
        ([59], "possible"),
        ([60], "likely"),
        ([79], "likely"),
        ([80], "very_likely"),
        ([40, 80], "likely"),
        ([None, 90], "very_likely"),
        ([None], "possible"),
        ([], "possible"),
    ],
)
def test_confidence_words(chances, word):
    assert confidence(chances, LIMITS) == word


@pytest.mark.parametrize("ahead", [[], [None, 40, 40, 40, 40, 40, 40, 40]])
def test_no_rule_fires_without_a_forecast_for_today(ahead):
    findings = evaluate(weather(ahead), LIMITS)
    assert len(findings) == len(Product)
    assert not any(finding.advisory for finding in findings)
    assert "no up-to-date forecast" in findings[0].reason


def test_rules_work_without_any_measured_rain():
    findings = evaluate(weather([40] + [0] * 9, past=[], crops=(HARVEST,)), LIMITS)
    fired = {finding.product for finding in findings if finding.advisory}
    assert fired == {Product.HEAVY_RAIN, Product.HARVEST_WINDOW, Product.WEEKLY_OUTLOOK}


# --- How many messages go out ----------------------------------------------------------

HEAVY = advisory(Product.HEAVY_RAIN, [0, 50, 0, 0, 0, 0, 0])
ONSET = advisory(Product.RAIN_ONSET, [8, 8, 8, 1, 1] + AFTER)
OUTLOOK = advisory(Product.WEEKLY_OUTLOOK, [2] * 7)


def sent(found, days_ago=0) -> Sent:
    return Sent(found.product, on(-days_ago), found.start, found.end, found.is_urgent)


def test_one_weekly_message_and_the_most_serious_wins():
    assert choose([OUTLOOK, ONSET], TODAY, True) == [ONSET]
    assert choose([OUTLOOK], TODAY, True) == [OUTLOOK]
    assert choose([OUTLOOK, ONSET], TODAY, False) == []
    assert choose([OUTLOOK], TODAY, True, [sent(ONSET)]) == []


def test_urgent_alerts_go_out_any_day_but_once():
    assert choose([OUTLOOK, HEAVY], TODAY, False) == [HEAVY]
    assert choose([OUTLOOK, HEAVY], TODAY, True) == [HEAVY, OUTLOOK]
    assert choose([HEAVY], TODAY, False, [sent(HEAVY, days_ago=1)]) == []
    other_day = replace(HEAVY, start=on(3), end=on(3))
    assert choose([other_day], TODAY, False, [sent(HEAVY, days_ago=1)]) == [other_day]
    assert choose([other_day], TODAY, False, [sent(HEAVY)]) == []  # one alert a day


# --- Yearly periods --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("period", "today", "expected"),
    [
        ((6, 1, 9, 30), date(2026, 6, 1), (date(2026, 6, 1), date(2026, 9, 30))),
        ((6, 1, 9, 30), date(2026, 9, 30), (date(2026, 6, 1), date(2026, 9, 30))),
        ((6, 1, 9, 30), date(2026, 10, 1), (date(2027, 6, 1), date(2027, 9, 30))),
        ((10, 1, 1, 31), date(2026, 12, 31), (date(2026, 10, 1), date(2027, 1, 31))),
        ((10, 1, 1, 31), date(2027, 1, 31), (date(2026, 10, 1), date(2027, 1, 31))),
        ((10, 1, 1, 31), date(2027, 2, 1), (date(2027, 10, 1), date(2028, 1, 31))),
        ((2, 1, 2, 29), date(2026, 1, 1), (date(2026, 2, 1), date(2026, 2, 28))),
    ],
)
def test_yearly_periods_become_real_dates(period, today, expected):
    assert YearlyPeriod(*period).near(today) == expected
