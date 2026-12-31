from django.apps import AppConfig


class DashboardConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "dashboard"
    verbose_name = "Officers"

    def ready(self):
        from . import throttle  # noqa: F401  (listens for failed logins)
