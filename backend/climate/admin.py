from django.contrib import admin

from .models import DataRun, ForecastDay, RainfallDay, RainfallNormal


class ReadOnlyAdmin(admin.ModelAdmin):
    """Weather comes from the data jobs, so it can be looked at but not changed."""

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


COVERED = ("woreda", admin.RelatedOnlyFieldListFilter)


@admin.register(RainfallDay)
class RainfallDayAdmin(ReadOnlyAdmin):
    list_display = ("woreda", "date", "mm", "is_preliminary", "source")
    list_filter = (COVERED, "is_preliminary", "source")
    list_select_related = ("woreda",)
    date_hierarchy = "date"


@admin.register(RainfallNormal)
class RainfallNormalAdmin(ReadOnlyAdmin):
    list_display = ("woreda", "month", "dekad", "mean_mm", "p20_mm", "p80_mm", "years", "source")
    list_filter = (COVERED, "month")
    list_select_related = ("woreda",)


@admin.register(ForecastDay)
class ForecastDayAdmin(ReadOnlyAdmin):
    list_display = ("woreda", "date", "rain_mm", "rain_chance", "issued_on", "source")
    list_filter = (COVERED, "source")
    list_select_related = ("woreda",)
    date_hierarchy = "issued_on"


@admin.register(DataRun)
class DataRunAdmin(ReadOnlyAdmin):
    list_display = ("job", "status", "started_at", "finished_at", "message")
    list_filter = ("status", "job")
