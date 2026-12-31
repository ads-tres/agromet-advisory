from django.contrib import admin

from .models import Officer


@admin.register(Officer)
class OfficerAdmin(admin.ModelAdmin):
    list_display = ("user", "role", "place")
    list_filter = ("role",)
    list_select_related = ("user", "woreda", "zone")
    autocomplete_fields = ("user", "woreda", "zone")
