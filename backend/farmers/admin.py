from django.contrib import admin

from .models import ConsentText


@admin.register(ConsentText)
class ConsentTextAdmin(admin.ModelAdmin):
    """Farmers themselves are only on the officers' pages, where every look is limited."""

    list_display = ("language", "version", "checked_by", "created_at")

    def get_readonly_fields(self, request, obj=None):
        return ("language", "version", "text") if obj else ()

    def has_delete_permission(self, request, obj=None):
        return False
