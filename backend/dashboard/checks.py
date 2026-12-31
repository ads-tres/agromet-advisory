"""Warn before a real server runs with demo settings."""

from django.conf import settings
from django.core.checks import Tags, Warning, register


@register(Tags.security, deploy=True)
def no_demo_settings(app_configs, **kwargs):
    found = []
    if settings.DEMO_MODE:
        found.append(Warning("DEMO_MODE is on. Set it to False on a real server.", id="demo.W001"))
    if settings.DEMO_DATE:
        found.append(Warning("DEMO_DATE is set, so the app lives in the past.", id="demo.W002"))
    if settings.FORECAST_SOURCE != "emi":
        found.append(
            Warning(
                f'The forecast comes from "{settings.FORECAST_SOURCE}", not from EMI.',
                hint="Real farmers need EMI's official forecast. See docs/HUMAN-TODO.md.",
                id="demo.W003",
            )
        )
    return found
