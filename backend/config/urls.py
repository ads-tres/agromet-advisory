from django.contrib import admin
from django.urls import include, path

from api.api import api

admin.site.site_header = "AgroMet Advisory"
admin.site.site_title = "AgroMet Advisory"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", api.urls),
    path("farmers/", include("farmers.urls")),
    path("", include("messaging.urls")),
    path("", include("telegram_bot.urls")),
    path("", include("dashboard.urls")),
]
