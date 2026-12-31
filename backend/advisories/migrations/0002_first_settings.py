"""The first rule settings and the national seasons, both waiting for approval."""

from django.db import migrations

SETTINGS = {
    "version": "2026-12 draft",
    "in_use": True,
    "source": (
        "Heavy rain (more than 30 mm in 24 hours) and the limits for drier and wetter than usual "
        "(75% and 125%): EMI agrometeorological bulletins of June and September 2024.\n"
        "Rainy day (1 mm) and start of the rains (20 mm in 5 days on at least 3 days, then no dry "
        "stretch over 7 days in 21 days): study for East Africa, doi:10.1007/s00704-023-04433-0.\n"
        "The rest (dry spell, harvest, wet and dry weeks, likely and very likely, days to look "
        "ahead) are this project's starting points. EMI should confirm all of them."
    ),
    "rainy_day_mm": 1,
    "heavy_rain_mm": 30,
    "heavy_rain_lookahead_days": 5,
    "onset_total_mm": 20,
    "onset_days": 5,
    "onset_rainy_days": 3,
    "onset_max_dry_days": 7,
    "onset_check_days": 21,
    "onset_lookahead_days": 7,
    "dry_spell_days": 7,
    "dry_spell_lookahead_days": 7,
    "harvest_dry_days": 5,
    "harvest_lookahead_days": 7,
    "wet_week_from_days": 4,
    "dry_week_up_to_days": 1,
    "drier_below_percent": 75,
    "wetter_above_percent": 125,
    "compare_from_week_mm": 2.5,
    "likely_from_percent": 60,
    "very_likely_from_percent": 80,
    "min_known_percent": 80,
}

# EMI's three seasons.
SEASONS = [
    ("Belg", "በልግ", "Arfaasaa", (2, 1, 5, 31), True),
    ("Kiremt", "ክረምት", "Ganna", (6, 1, 9, 30), True),
    ("Bega", "በጋ", "Bona", (10, 1, 1, 31), False),
]


def add(apps, schema_editor):
    apps.get_model("advisories", "ThresholdSet").objects.create(**SETTINGS)
    season = apps.get_model("advisories", "Season")
    for name_en, name_am, name_om, period, is_rainy in SEASONS:
        start_month, start_day, end_month, end_day = period
        season.objects.create(
            name_en=name_en,
            name_am=name_am,
            name_om=name_om,
            start_month=start_month,
            start_day=start_day,
            end_month=end_month,
            end_day=end_day,
            is_rainy=is_rainy,
        )


def remove(apps, schema_editor):
    apps.get_model("advisories", "ThresholdSet").objects.filter(
        version=SETTINGS["version"]
    ).delete()
    apps.get_model("advisories", "Season").objects.filter(zone=None).delete()


class Migration(migrations.Migration):
    dependencies = [("advisories", "0001_rules_and_calendar")]
    operations = [migrations.RunPython(add, remove)]
