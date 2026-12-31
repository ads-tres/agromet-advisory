from difflib import get_close_matches

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from geo.models import Woreda, Zone
from geo.names import apply_names


class Command(BaseCommand):
    help = "Mark the woredas of one zone as covered by the service, and list them."

    def add_arguments(self, parser):
        parser.add_argument(
            "--zone",
            default=settings.DEMO_ZONE,
            help='Zone name, or "Region/Zone" when two regions share a name. Default: DEMO_ZONE.',
        )

    @transaction.atomic
    def handle(self, *args, **options):
        zone = self._find(options["zone"])
        Woreda.objects.exclude(zone=zone).filter(is_active=True).update(is_active=False)
        zone.woredas.update(is_active=True)
        without_names = apply_names(zone)

        woredas = list(zone.woredas.all())
        rural = [w for w in woredas if not w.is_town]
        self.stdout.write(self.style.SUCCESS(f"{zone} zone, {zone.region}"))
        self.stdout.write(f"\n{len(rural)} rural woredas that get farmer messages:")
        for woreda in rural:
            self.stdout.write(f"  {woreda.code:<16} {woreda.name_en}")
        self.stdout.write(f"\n{len(woredas) - len(rural)} towns, left out of farmer messages:")
        for woreda in woredas:
            if woreda.is_town:
                self.stdout.write(f"  {woreda.code:<16} {woreda.name_en}")
        if without_names:
            self.stdout.write(
                self.style.WARNING(
                    "\nNo Amharic or Afaan Oromo name yet for: "
                    + ", ".join(without_names)
                    + "\nAdd them in the admin or in geo/data/place_names.csv."
                )
            )

    @staticmethod
    def _find(wanted: str) -> Zone:
        region, _, name = wanted.rpartition("/")
        zones = Zone.objects.select_related("region")
        matches = zones.filter(name_en__iexact=name.strip())
        if region:
            matches = matches.filter(region__name_en__iexact=region.strip())
        if len(matches) == 1:
            return matches[0]
        if matches:
            options = ", ".join(f'"{z.region}/{z}"' for z in matches)
            raise CommandError(f"More than one zone is called {name}. Use one of: {options}")
        names = list(zones.values_list("name_en", flat=True))
        if not names:
            raise CommandError("No zones yet. Run load_boundaries first.")
        close = get_close_matches(name, names, n=5, cutoff=0.5)
        hint = f" Did you mean: {', '.join(close)}?" if close else ""
        raise CommandError(f"No zone called {wanted}.{hint}")
