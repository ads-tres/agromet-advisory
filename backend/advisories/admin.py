from django.contrib import admin

from .models import Crop, CropWindow, MessageText, Season, ThresholdSet


@admin.register(ThresholdSet)
class ThresholdSetAdmin(admin.ModelAdmin):
    """Change the numbers by saving a new version, so old messages can still be explained."""

    list_display = ("version", "in_use", "approved_by", "approved_on")
    save_as = True
    fieldsets = (
        (None, {"fields": ("version", "in_use", "source", "approved_by", "approved_on")}),
        ("Heavy rain", {"fields": ("rainy_day_mm", "heavy_rain_mm", "heavy_rain_lookahead_days")}),
        (
            "Start of the rains",
            {
                "fields": (
                    "onset_total_mm",
                    "onset_days",
                    "onset_rainy_days",
                    "onset_max_dry_days",
                    "onset_check_days",
                    "onset_lookahead_days",
                    "min_known_percent",
                )
            },
        ),
        ("Dry spell", {"fields": ("dry_spell_days", "dry_spell_lookahead_days")}),
        ("Harvest", {"fields": ("harvest_dry_days", "harvest_lookahead_days")}),
        (
            "Weekly outlook",
            {
                "fields": (
                    "wet_week_from_days",
                    "dry_week_up_to_days",
                    "drier_below_percent",
                    "wetter_above_percent",
                    "compare_from_week_mm",
                )
            },
        ),
        ("Confidence", {"fields": ("likely_from_percent", "very_likely_from_percent")}),
    )

    def get_readonly_fields(self, request, obj=None):
        if obj and obj.approved_on:
            return [field.name for field in obj._meta.fields if field.name != "in_use"]
        return []

    def has_delete_permission(self, request, obj=None):
        return obj is None or not (obj.in_use or obj.approved_on)


@admin.display(description="from")
def starts(window):
    return f"{window.start_day}/{window.start_month}"


@admin.display(description="to")
def ends(window):
    return f"{window.end_day}/{window.end_month}"


@admin.register(Season)
class SeasonAdmin(admin.ModelAdmin):
    list_display = ("name_en", "name_am", "name_om", "zone", starts, ends, "is_rainy")
    autocomplete_fields = ("zone",)


@admin.register(Crop)
class CropAdmin(admin.ModelAdmin):
    list_display = ("name_en", "name_am", "name_om")
    search_fields = ("name_en", "name_am", "name_om")


@admin.register(CropWindow)
class CropWindowAdmin(admin.ModelAdmin):
    list_display = ("crop", "stage", "zone", starts, ends, "is_approved", "source")
    list_filter = ("stage", "crop", ("zone", admin.RelatedOnlyFieldListFilter))
    list_select_related = ("crop", "zone")
    autocomplete_fields = ("zone", "crop")

    @admin.display(boolean=True, description="approved")
    def is_approved(self, window):
        return window.is_approved


@admin.register(MessageText)
class MessageTextAdmin(admin.ModelAdmin):
    list_display = ("meaning", "text", "language", "kind", "status", "reviewed_by", "approved_by")
    list_filter = ("status", "language", "kind")
    search_fields = ("text", "meaning", "key")
    readonly_fields = ("kind", "key", "language", "meaning")
    fieldsets = (
        (None, {"fields": ("meaning", "language", "text", "kind", "key")}),
        (
            "Language check",
            {
                "fields": ("status", "reviewed_by", "reviewed_on"),
                "description": "Changing the text sends it back to Draft. Save the new text "
                "first, then mark it as reviewed.",
            },
        ),
        ("Advice", {"fields": ("source", "source_url", "approved_by")}),
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
