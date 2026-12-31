"""Django settings for the agromet advisory service.

All deployment-specific values come from environment variables (see
.env.example at the repository root). Nothing secret is stored here.
"""

from datetime import date
from decimal import Decimal
from pathlib import Path

import environ
from celery.schedules import crontab
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env(
    DJANGO_DEBUG=(bool, False),
    DJANGO_ALLOWED_HOSTS=(list, []),
    DJANGO_CSRF_TRUSTED_ORIGINS=(list, []),
    DJANGO_TIME_ZONE=(str, "Africa/Addis_Ababa"),
    CELERY_TASK_ALWAYS_EAGER=(bool, False),
)

# Read a local .env file if one exists (for development only).
environ.Env.read_env(BASE_DIR.parent / ".env", overwrite=False)

SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env("DJANGO_DEBUG")
ALLOWED_HOSTS = env("DJANGO_ALLOWED_HOSTS")

# Encrypts farmers' phone numbers. Whoever loses it loses the numbers, so keep a copy.
PHONE_KEY = env("PHONE_KEY", default="") or (SECRET_KEY if DEBUG else "")
if not PHONE_KEY:
    raise ImproperlyConfigured("Set PHONE_KEY: a long random text that never changes.")
CSRF_TRUSTED_ORIGINS = env("DJANGO_CSRF_TRUSTED_ORIGINS")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.gis",
    "django_celery_beat",
    # Project apps
    "audit",
    "dashboard",
    "geo",
    "climate",
    "advisories",
    "farmers",
    "messaging",
    "telegram_bot",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "dashboard.context.demo",
                "dashboard.context.unread_replies",
            ],
        },
    },
]

# PostGIS. DATABASE_URL looks like postgis://user:password@host:5432/dbname
DATABASES = {"default": env.db("DATABASE_URL")}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Amharic and Afaan Oromo are added for farmer messages in step 5.
LANGUAGE_CODE = "en"
TIME_ZONE = env("DJANGO_TIME_ZONE")
USE_I18N = True
USE_TZ = True

# The zone the service covers. Applied with: python manage.py set_demo_zone
DEMO_ZONE = env("DEMO_ZONE", default="East Shewa")

# "log" writes messages to the log. "afromessage" sends real SMS, but only to
# the numbers in SMS_ALLOWED_NUMBERS. An empty list sends nothing.
SMS_BACKEND = env("SMS_BACKEND", default="log")
SMS_ALLOWED_NUMBERS = env.list("SMS_ALLOWED_NUMBERS", default=[])
SMS_PER_SECOND = env.float("SMS_PER_SECOND", default=5)  # ask the SMS company what it allows
SMS_PRICE_BIRR = Decimal(env("SMS_PRICE_BIRR")) if env("SMS_PRICE_BIRR", default="") else None
AFROMESSAGE_API_TOKEN = env("AFROMESSAGE_API_TOKEN", default="")
AFROMESSAGE_SENDER = env("AFROMESSAGE_SENDER", default="")
AFROMESSAGE_IDENTIFIER = env("AFROMESSAGE_IDENTIFIER", default="")
# Where the SMS company sends delivery reports and replies. Without the secret
# those addresses don't exist.
PUBLIC_URL = env("PUBLIC_URL", default="")
SMS_WEBHOOK_SECRET = env("SMS_WEBHOOK_SECRET", default="")

# The Telegram bot for development agents. Both come from @BotFather.
TELEGRAM_BOT_TOKEN = env("TELEGRAM_BOT_TOKEN", default="")
TELEGRAM_BOT_USERNAME = env("TELEGRAM_BOT_USERNAME", default="").lstrip("@")

# Lets a ministry system read the totals at /api/reach, sent as X-API-Key.
# Empty: nobody can.
REACH_API_KEY = env("REACH_API_KEY", default="")

# In demo mode, messages that nobody has checked yet can be "sent" to the log.
# They can never go out as real SMS.
DEMO_MODE = env.bool("DEMO_MODE", default=False)

# "open-meteo" (demo only), "emi" (once there's a data agreement) or "sample".
FORECAST_SOURCE = env("FORECAST_SOURCE", default="open-meteo")

# Pretend it's this day (YYYY-MM-DD), to show the rainy season in a demo.
DEMO_DATE = date.fromisoformat(env("DEMO_DATE")) if env("DEMO_DATE", default="") else None

# Downloaded data. Never committed; see data/README.md.
DATA_DIR = Path(env("DATA_DIR", default=str(BASE_DIR.parent / "data")))
DOWNLOAD_DIR = Path(env("DOWNLOAD_DIR", default=str(DATA_DIR / "raw")))  # a volume in Docker

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = Path(env("DJANGO_MEDIA_ROOT", default=str(BASE_DIR / "media")))

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "home"
LOGOUT_REDIRECT_URL = "login"
# Refuses to try a password after too many failures; see dashboard/throttle.py.
AUTHENTICATION_BACKENDS = ["dashboard.throttle.ThrottledBackend"]

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Celery: scheduled data pulls and message sending.
CELERY_BROKER_URL = env("CELERY_BROKER_URL", default="redis://localhost:6379/0")
CELERY_RESULT_BACKEND = env("CELERY_RESULT_BACKEND", default=CELERY_BROKER_URL)
CELERY_TIMEZONE = TIME_ZONE
CELERY_TASK_ALWAYS_EAGER = env("CELERY_TASK_ALWAYS_EAGER")
CELERY_TASK_EAGER_PROPAGATES = True
CELERY_BEAT_SCHEDULER = "django_celery_beat.schedulers:DatabaseScheduler"
# Times in Ethiopia. Copied into the database when beat starts; seen in the admin.
CELERY_BEAT_SCHEDULE = {
    "Fetch the forecast every morning": {
        "task": "climate.fetch_forecast",
        "schedule": crontab(hour=5, minute=30),
    },
    "Make the weekly messages every Monday": {
        "task": "advisories.make_weekly_messages",
        "schedule": crontab(hour=6, minute=0, day_of_week="monday"),
    },
    "Look for urgent alerts every morning": {
        "task": "advisories.make_alerts",
        "schedule": crontab(hour=6, minute=10),
    },
    "Send messages that got stuck": {
        "task": "messaging.send_waiting",
        "schedule": crontab(minute="*/10"),
    },
    "Update rainfall every Sunday": {
        "task": "climate.update_rainfall",
        "schedule": crontab(hour=4, minute=10, day_of_week="sunday"),
    },
}

# Production security settings, active whenever DEBUG is off.
# Not switched on by themselves, because they'd also bind other sites on the same
# domain: HSTS for subdomains (W005) and browser preloading (W021).
SILENCED_SYSTEM_CHECKS = ["security.W005", "security.W021"]
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = env.bool("DJANGO_SECURE_SSL_REDIRECT", default=True)
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    # Browsers remember for a day to use https. Raise it once the site runs well.
    SECURE_HSTS_SECONDS = env.int("DJANGO_SECURE_HSTS_SECONDS", default=86400)
    SECURE_CONTENT_TYPE_NOSNIFF = True

# Phone numbers never reach a log line or an error page; see farmers/privacy.py.
DEFAULT_EXCEPTION_REPORTER = "farmers.privacy.PhoneSafeReporter"
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {"hide_phones": {"()": "farmers.privacy.PhoneFilter"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "filters": ["hide_phones"]}},
    # Django's own server writes every address it serves, so it needs the filter too.
    "loggers": {
        "django.server": {"handlers": ["console"], "level": "INFO", "propagate": False},
        # It writes whole addresses, and Telegram's addresses contain the bot's token.
        "httpx": {"handlers": ["console"], "level": "WARNING", "propagate": False},
    },
    "root": {"handlers": ["console"], "level": env("DJANGO_LOG_LEVEL", default="INFO")},
}
