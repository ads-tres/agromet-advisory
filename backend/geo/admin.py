from django.contrib import admin
from django.db.models import Count

from .models import Kebele, Region, Woreda, Zone
from .svg import Shape, draw

NAMES = ("name_en", "name_am", "name_om")


@admin.register(Region)
class RegionAdmin(admin.ModelAdmin):
    list_display = (*NAMES, "code")
    search_fields = (*NAMES, "code")


@admin.register(Zone)
class ZoneAdmin(admin.ModelAdmin):
    list_display = (*NAMES, "region", "woreda_count", "code")
    list_filter = ("region",)
    list_select_related = ("region",)
    search_fields = (*NAMES, "code")

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(woreda_total=Count("woredas"))

    @admin.display(description="woredas", ordering="woreda_total")
    def woreda_count(self, zone):
        return zone.woreda_total


@admin.register(Woreda)
class WoredaAdmin(admin.ModelAdmin):
    list_display = (*NAMES, "zone", "is_active", "is_town", "code")
    list_filter = ("is_active", "is_town", "zone__region")
    list_select_related = ("zone",)
    search_fields = (*NAMES, "code", "zone__name_en")
    autocomplete_fields = ("zone",)
    # Boundaries come from load_boundaries and are too large to edit by hand.
    fields = (
        *NAMES,
        "zone",
        "is_active",
        "is_town",
        "code",
        "map_preview",
        "source",
        "source_date",
    )
    readonly_fields = ("code", "map_preview", "source", "source_date")

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        if request.resolver_match and request.resolver_match.url_name.endswith("_changelist"):
            queryset = queryset.defer("boundary")
        return queryset

    def has_add_permission(self, request):
        return False

    @admin.display(description="map")
    def map_preview(self, woreda):
        return draw([Shape(woreda.boundary, woreda.name_en)], label=f"Map of {woreda}")


@admin.register(Kebele)
class KebeleAdmin(admin.ModelAdmin):
    list_display = (*NAMES, "woreda")
    list_filter = (("woreda", admin.RelatedOnlyFieldListFilter),)
    list_select_related = ("woreda",)
    search_fields = (*NAMES, "woreda__name_en")
    autocomplete_fields = ("woreda",)
