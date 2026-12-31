from django.conf import settings


def demo(request) -> dict:
    """Pages say so when nothing on them is real."""
    return {"demo_mode": settings.DEMO_MODE}
