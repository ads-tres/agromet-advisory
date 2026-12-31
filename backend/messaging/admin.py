from django.contrib import admin

from climate.admin import ReadOnlyAdmin

from .models import OutboundMessage


@admin.register(OutboundMessage)
class OutboundMessageAdmin(ReadOnlyAdmin):
    """To see why an SMS failed. The farmer's number isn't shown."""

    list_display = ("id", "message", "language", "status", "note", "gateway", "sent_at")
    list_filter = ("status", "gateway")
    list_select_related = ("message__woreda",)
    exclude = ("farmer",)
