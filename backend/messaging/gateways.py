"""How an SMS leaves the system. Which way is used is set by SMS_BACKEND."""

import logging

import httpx
from django.conf import settings

from farmers.phones import InvalidPhone, mask, normalise

logger = logging.getLogger("agromet.sms")


class Refused(Exception):
    """It wasn't sent and won't be, for example because the number isn't allowed."""


class NotAllowed(Refused):
    """Our own safety switch stopped it."""


class TryLater(Exception):
    """It certainly wasn't sent, so it can be tried again."""


class Unsure(Exception):
    """The connection broke halfway. It may have been sent, so it's not tried again."""


class Gateway:
    name: str
    is_real: bool  # whether phones really ring

    def send(self, to: str, text: str, reference: str) -> str:
        """Send one SMS and return the company's id for it."""
        raise NotImplementedError


class LogGateway(Gateway):
    """Writes the message to the log. Nobody receives anything."""

    name = "log"
    is_real = False

    def send(self, to, text, reference):
        logger.info("SMS %s (only written here): %s", reference, text)
        return ""


def allowed_numbers() -> set[str]:
    """The numbers that may get a real SMS. Anything unreadable in the list is left out."""
    found = set()
    for number in settings.SMS_ALLOWED_NUMBERS:
        try:
            found.add(normalise(number))
        except InvalidPhone:
            logger.warning("SMS_ALLOWED_NUMBERS has an entry that isn't a mobile number")
    return found


class AfroMessage(Gateway):
    """AfroMessage, an SMS company in Ethiopia.

    Its own reference (afromessage.com/developers) couldn't be read while this
    was written. The fields below are what its public client packages agree on:
    POST /send with to, message, from, sender and callback; errors come back
    with status 200 and "acknowledge": "error". Check it with one real SMS:
    python manage.py send_test_sms <your number>
    """

    name = "afromessage"
    is_real = True
    URL = "https://api.afromessage.com/api"

    def __init__(self, client: httpx.Client | None = None):
        self.client = client or httpx.Client(timeout=20)

    def send(self, to, text, reference):
        # The safety switch is here, so that no other code can get around it.
        if to not in allowed_numbers():
            raise NotAllowed("This number isn't in SMS_ALLOWED_NUMBERS.")
        if not settings.AFROMESSAGE_API_TOKEN:
            raise Refused("AFROMESSAGE_API_TOKEN isn't set.")
        body = {"to": to, "message": text}
        if settings.AFROMESSAGE_IDENTIFIER:
            body["from"] = settings.AFROMESSAGE_IDENTIFIER
        if settings.AFROMESSAGE_SENDER:
            body["sender"] = settings.AFROMESSAGE_SENDER
        if settings.PUBLIC_URL and settings.SMS_WEBHOOK_SECRET:
            address = f"sms/delivery/{settings.SMS_WEBHOOK_SECRET}/{reference}/"
            body["callback"] = f"{settings.PUBLIC_URL.rstrip('/')}/{address}"
        try:
            response = self.client.post(
                f"{self.URL}/send",
                json=body,
                headers={"Authorization": f"Bearer {settings.AFROMESSAGE_API_TOKEN}"},
            )
        except (httpx.ConnectError, httpx.ConnectTimeout) as error:
            raise TryLater("AfroMessage can't be reached.") from error
        except httpx.HTTPError as error:
            raise Unsure("The connection to AfroMessage broke off.") from error
        return self._read(response)

    @staticmethod
    def _read(response: httpx.Response) -> str:
        if response.status_code == 429:
            raise TryLater("AfroMessage asked to slow down.")
        if response.status_code >= 500:
            raise Unsure(f"AfroMessage answered with error {response.status_code}.")
        try:
            answer = response.json()
        except ValueError:
            answer = {}
        details = answer.get("response") if isinstance(answer, dict) else None
        if response.status_code == 200 and answer.get("acknowledge") == "success":
            return str((details or {}).get("message_id") or "")
        if response.status_code == 200 and not answer:
            raise Unsure("AfroMessage's answer couldn't be read.")
        errors = details.get("errors") if isinstance(details, dict) else details
        errors = "; ".join(map(str, errors)) if isinstance(errors, list) else str(errors or "")
        raise Refused(mask(f"AfroMessage refused it ({response.status_code}). {errors}".strip()))


GATEWAYS = {gateway.name: gateway for gateway in (LogGateway, AfroMessage)}


def get_gateway() -> Gateway:
    if settings.SMS_BACKEND not in GATEWAYS:
        raise ValueError(f'SMS_BACKEND is "{settings.SMS_BACKEND}". Use {" or ".join(GATEWAYS)}.')
    return GATEWAYS[settings.SMS_BACKEND]()
