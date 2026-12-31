"""Ethiopian mobile numbers: one way to write them, and how they're kept secret."""

import base64
import hashlib
import hmac
import re
from functools import lru_cache

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from django.conf import settings

# Anything that looks like a full mobile number, however it's written.
PHONE = re.compile(r"(?<!\d)(?:(?:\+|00)?251|0)[\s.-]?[79](?:[\s.-]?\d){8}(?!\d)")


class InvalidPhone(ValueError):
    """Not an Ethiopian mobile number. The number itself is never in the message."""


def normalise(text: str) -> str:
    """Any usual way of writing a number, as +251 and nine digits."""
    digits = re.sub(r"[\s().\-]", "", text or "")
    found = re.fullmatch(r"(?:(?:\+|00)?251|0)?([79]\d{8})", digits)
    if not found:
        raise InvalidPhone(
            "This isn't an Ethiopian mobile number. It should look like 0911 234567."
        )
    return f"+251{found.group(1)}"


def mask(text: str) -> str:
    """Hide every phone number in a text."""
    return PHONE.sub("[phone]", text)


@lru_cache
def _derive(secret: str, purpose: str) -> bytes:
    """Separate keys for separate purposes, from the one PHONE_KEY."""
    return HKDF(hashes.SHA256(), length=32, salt=None, info=purpose.encode()).derive(
        secret.encode()
    )


def _fernet() -> Fernet:
    return Fernet(base64.urlsafe_b64encode(_derive(settings.PHONE_KEY, "encrypt")))


def encrypt(phone: str) -> str:
    return _fernet().encrypt(phone.encode()).decode()


def decrypt(token: str) -> str:
    return _fernet().decrypt(token.encode()).decode()


def lookup(phone: str) -> str:
    """Always the same for the same number, and useless without the key."""
    return hmac.new(
        _derive(settings.PHONE_KEY, "lookup"), phone.encode(), hashlib.sha256
    ).hexdigest()
