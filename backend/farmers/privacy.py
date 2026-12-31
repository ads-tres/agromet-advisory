"""Keep phone numbers out of logs and error pages, even when a programmer forgets."""

import logging

from django.conf import settings
from django.views.debug import ExceptionReporter

from .phones import mask


class PhoneFilter(logging.Filter):
    """Hides phone numbers, and the SMS company's secret, in every log line.

    Set up in LOGGING in config/settings.py.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        hidden = mask(message)
        if secret := settings.SMS_WEBHOOK_SECRET:  # it's part of an address
            hidden = hidden.replace(secret, "[secret]")
        if hidden != message:
            record.msg, record.args = hidden, ()
        if record.exc_info and not record.exc_text:
            record.exc_text = logging.Formatter().formatException(record.exc_info)
        if record.exc_text:
            record.exc_text = mask(record.exc_text)
        return True


class PhoneSafeReporter(ExceptionReporter):
    """Hides phone numbers on error pages and in error emails, also while DEBUG is on."""

    def get_traceback_html(self):
        return mask(super().get_traceback_html())

    def get_traceback_text(self):
        return mask(super().get_traceback_text())
