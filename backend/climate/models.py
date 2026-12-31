"""Rainfall and forecasts for each woreda."""

from datetime import date, timedelta

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from geo.models import Woreda

SAMPLE = "Sample"


class RainfallDay(models.Model):
    """Rain that fell on one day, averaged over the woreda."""

    woreda = models.ForeignKey(Woreda, on_delete=models.CASCADE, related_name="rainfall_days")
    date = models.DateField()
    mm = models.FloatField("rain (mm)", validators=[MinValueValidator(0)])
    is_preliminary = models.BooleanField("preliminary", default=False)
    source = models.CharField(max_length=40)

    class Meta:
        ordering = ["-date"]
        verbose_name = "daily rain"
        verbose_name_plural = "daily rain"
        constraints = [
            models.UniqueConstraint(fields=["woreda", "date"], name="one_rain_total_per_day")
        ]

    def __str__(self) -> str:
        return f"{self.woreda}, {self.date}: {self.mm:.1f} mm"


class RainfallNormal(models.Model):
    """The usual rain in one ten-day period, from 1991 to 2020."""

    woreda = models.ForeignKey(Woreda, on_delete=models.CASCADE, related_name="normals")
    month = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(12)]
    )
    dekad = models.PositiveSmallIntegerField(
        "ten-day period", validators=[MinValueValidator(1), MaxValueValidator(3)]
    )
    mean_mm = models.FloatField("average (mm)")
    p20_mm = models.FloatField("dry year (mm)", help_text="One year in five is drier than this.")
    p80_mm = models.FloatField("wet year (mm)", help_text="One year in five is wetter than this.")
    years = models.PositiveSmallIntegerField("years used")
    source = models.CharField(max_length=40)

    class Meta:
        ordering = ["woreda", "month", "dekad"]
        verbose_name = "normal rain"
        verbose_name_plural = "normal rain"
        constraints = [
            models.UniqueConstraint(
                fields=["woreda", "month", "dekad"], name="one_normal_per_period"
            )
        ]

    def __str__(self) -> str:
        return f"{self.woreda}, month {self.month} part {self.dekad}: {self.mean_mm:.0f} mm"


class ForecastDayQuerySet(models.QuerySet):
    def latest_for(self, woreda: Woreda, today: date, max_age_days: int = 2):
        """The newest forecast for a woreda, from today on. Empty if it's out of date."""
        issued = (
            self.filter(woreda=woreda, issued_on__lte=today)
            .filter(issued_on__gte=today - timedelta(days=max_age_days))
            .order_by("-issued_on")
            .values_list("issued_on", flat=True)
            .first()
        )
        if issued is None:
            return self.none()
        return self.filter(woreda=woreda, issued_on=issued, date__gte=today).order_by("date")


class ForecastDay(models.Model):
    """One day of a forecast. Old forecasts are kept, so they can be checked later."""

    woreda = models.ForeignKey(Woreda, on_delete=models.CASCADE, related_name="forecast_days")
    source = models.CharField(max_length=40)
    issued_on = models.DateField()
    date = models.DateField()
    rain_mm = models.FloatField("rain (mm)")
    rain_chance = models.PositiveSmallIntegerField("chance of rain (%)", null=True, blank=True)
    temp_min = models.FloatField("coldest (°C)", null=True, blank=True)
    temp_max = models.FloatField("hottest (°C)", null=True, blank=True)

    objects = ForecastDayQuerySet.as_manager()

    class Meta:
        ordering = ["-issued_on", "date"]
        verbose_name = "forecast day"
        constraints = [
            models.UniqueConstraint(
                fields=["woreda", "issued_on", "date"], name="one_forecast_per_day_and_issue"
            )
        ]

    def __str__(self) -> str:
        return f"{self.woreda}, {self.date}: {self.rain_mm:.1f} mm (issued {self.issued_on})"


class DataRun(models.Model):
    """One attempt to fetch data, so that failures can be seen in the admin."""

    class Status(models.TextChoices):
        RUNNING = "running", "Running"
        DONE = "done", "Done"
        FAILED = "failed", "Failed"

    job = models.CharField(max_length=60)
    status = models.CharField(max_length=10, choices=Status, default=Status.RUNNING)
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    message = models.TextField(blank=True)

    class Meta:
        ordering = ["-started_at"]

    def __str__(self) -> str:
        return f"{self.job}: {self.get_status_display().lower()}"
