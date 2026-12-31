import time

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.test import Client

from advisories.models import Batch, Message
from config.clock import monday_of, today
from dashboard.management.commands.setup_demo import Quiet
from dashboard.models import Officer
from messaging.gateways import get_gateway
from messaging.models import OutboundMessage

PAGES = ["/", "/weather/", "/farmers/", "/farmers/new/", "/farmers/import/", "/reports/"]
PAGES += ["/agents/", "/replies/", "/reach/", "/reach/summary/", "/batches/", "/warnings/new/"]
PAGES += ["/log/"]
WAIT_SECONDS = 90


def site_name() -> str:
    """A name this site answers to. On your own computer that's localhost."""
    names = [name.lstrip(".") for name in settings.ALLOWED_HOSTS if name != "*"]
    return names[0] if names else "localhost"


class Command(BaseCommand):
    help = (
        "Walk through the whole demo once, the way you'll show it, then put this week back. "
        "Run it before the meeting, with the internet off."
    )

    def handle(self, *args, **options):
        if not settings.DEMO_MODE:
            raise CommandError("Set DEMO_MODE=True in .env first. This is only for a demo.")
        if get_gateway().is_real:
            raise CommandError("SMS_BACKEND sends real messages. Set it to log for a rehearsal.")
        officer = Officer.objects.filter(role=Officer.Role.ZONE, user__username="zone").first()
        if officer is None:
            raise CommandError("There is no demo yet. Run setup_demo first.")

        call_command("setup_demo", start_over=True, stdout=Quiet())
        client = Client(SERVER_NAME=site_name())
        client.force_login(officer.user)
        for page in PAGES:
            self._open(client, page)
        self._done(f"All {len(PAGES)} pages open")

        batch = Batch.objects.get(day__gte=monday_of(today()), kind=Batch.Kind.WEEKLY)
        message = batch.messages.filter(status=Message.Status.WAITING).first()
        words = {body.language: body.text for body in message.bodies.all()}
        self._post(client, f"/messages/{message.pk}/edit/", words)
        self._post(client, f"/batches/{batch.pk}/approve/")
        self._open(client, f"/batches/{batch.pk}/send/")
        self._done(f"{batch.messages.count()} messages checked and approved")

        self._post(client, f"/batches/{batch.pk}/send/", {"sure": "yes"})
        batch.refresh_from_db()
        if not batch.is_sent:
            raise CommandError("Sending didn't work. Open the page and read what it says.")
        count = self._wait(batch)
        self._done(f"{count} SMS sent, to the log only")
        self._open(client, f"/batches/{batch.pk}/scripts/")
        self._done("The radio and call scripts open")

        call_command("setup_demo", start_over=True, stdout=Quiet())
        self._done("This week is back to the start")
        self.stdout.write(self.style.SUCCESS("\nThe demo works."))

    def _wait(self, batch: Batch) -> int:
        """The worker sends in the background, so give it some time."""
        rows = OutboundMessage.objects.filter(message__batch=batch)
        waiting = rows.filter(
            status__in=[OutboundMessage.Status.QUEUED, OutboundMessage.Status.SENDING]
        )
        for _ in range(WAIT_SECONDS):
            if rows.exists() and not waiting.exists():
                return rows.exclude(sent_at=None).count()
            time.sleep(1)
        raise CommandError(
            f"{waiting.count()} messages are still waiting after {WAIT_SECONDS} seconds. "
            "Is the worker running? With Docker: docker compose ps"
        )

    def _open(self, client: Client, page: str) -> None:
        response = client.get(page, secure=True)
        if response.status_code != 200:
            raise CommandError(f"{page} answered {response.status_code}.")

    def _post(self, client: Client, page: str, data: dict | None = None) -> None:
        response = client.post(page, data or {}, secure=True)
        if response.status_code != 302:
            raise CommandError(f"{page} didn't work: {response.status_code}.")

    def _done(self, what: str) -> None:
        self.stdout.write(f"{self.style.SUCCESS('OK')}  {what}")
