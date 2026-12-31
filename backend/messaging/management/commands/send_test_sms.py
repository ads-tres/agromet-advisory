from uuid import uuid4

from django.core.management.base import BaseCommand, CommandError

from farmers.phones import InvalidPhone, normalise
from messaging.gateways import Refused, TryLater, Unsure, get_gateway


class Command(BaseCommand):
    help = (
        "Send one short test SMS, to check the account with the SMS company. The number has to "
        "be in SMS_ALLOWED_NUMBERS, and SMS_BACKEND has to be afromessage for a real one."
    )

    def add_arguments(self, parser):
        parser.add_argument("number", help="For example 0911234567")

    def handle(self, *args, **options):
        gateway = get_gateway()
        try:
            number = normalise(options["number"])
            found = gateway.send(
                number, "Test from AgroMet Advisory. No answer needed.", str(uuid4())
            )
        except (InvalidPhone, Refused, TryLater, Unsure) as problem:
            raise CommandError(str(problem)) from problem
        if gateway.is_real:
            self.stdout.write(self.style.SUCCESS(f"Sent. The company's id: {found or 'none'}"))
        else:
            self.stdout.write('Only written to the log, because SMS_BACKEND is "log".')
