from django.conf import settings

from messaging.models import InboundMessage


def demo(request) -> dict:
    """Pages say so when nothing on them is real."""
    return {"demo_mode": settings.DEMO_MODE}


def unread_replies(request) -> dict:
    """For the menu: how many farmers' replies nobody has read yet."""
    officer = getattr(request, "officer", None)
    if officer is None:
        return {}
    unread = InboundMessage.objects.filter(
        kind=InboundMessage.Kind.OTHER,
        read_at__isnull=True,
        farmer__household__kebele__woreda__in=officer.woredas(),
    )
    return {"unread_replies": unread.count()}
