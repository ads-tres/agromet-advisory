from django.apps import AppConfig


class DashboardConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "dashboard"
    verbose_name = "Officers"

    def ready(self):
        from . import checks, throttle  # noqa: F401  (they register themselves)
