"""Places: regions, zones, woredas and kebeles."""

from django.contrib.gis.db import models

SAMPLE_PREFIX = "SAMPLE"


class Named(models.Model):
    name_en = models.CharField("name in English", max_length=120)
    name_am = models.CharField("name in Amharic", max_length=120, blank=True)
    name_om = models.CharField("name in Afaan Oromo", max_length=120, blank=True)

    class Meta:
        abstract = True
        ordering = ["name_en"]

    def __str__(self) -> str:
        return self.name_en

    def name_in(self, language: str) -> str:
        """The name in "am" or "om", or the English name while that one is missing."""
        return getattr(self, f"name_{language}", "") or self.name_en


class Region(Named):
    code = models.CharField("official code", max_length=60, unique=True)


class Zone(Named):
    region = models.ForeignKey(Region, on_delete=models.PROTECT, related_name="zones")
    code = models.CharField("official code", max_length=60, unique=True)


class WoredaQuerySet(models.QuerySet):
    def active(self):
        """Woredas covered by the service, towns included."""
        return self.filter(is_active=True)

    def for_farmers(self):
        """Woredas whose farmers get messages."""
        return self.active().filter(is_town=False)

    def containing(self, point):
        return self.filter(boundary__covers=point)


class Woreda(Named):
    zone = models.ForeignKey(Zone, on_delete=models.PROTECT, related_name="woredas")
    code = models.CharField("official code", max_length=60, unique=True)
    boundary = models.MultiPolygonField(srid=4326)
    inner_point = models.PointField("point inside the boundary", srid=4326)
    is_town = models.BooleanField(
        "town", default=False, help_text="Farmer messages are not sent to towns."
    )
    is_active = models.BooleanField(
        "covered", default=False, help_text="Covered by the service. Set by set_demo_zone."
    )
    source = models.CharField("boundary source", max_length=200, blank=True)
    source_date = models.DateField("boundary date", null=True, blank=True)

    objects = WoredaQuerySet.as_manager()

    @property
    def is_sample(self) -> bool:
        """True while the shape is made up, before the real boundaries are loaded."""
        return self.code.startswith(SAMPLE_PREFIX)


class Kebele(Named):
    woreda = models.ForeignKey(Woreda, on_delete=models.PROTECT, related_name="kebeles")
    code = models.CharField("official code", max_length=60, blank=True)

    class Meta(Named.Meta):
        constraints = [
            models.UniqueConstraint(fields=["woreda", "name_en"], name="one_kebele_name_per_woreda")
        ]
