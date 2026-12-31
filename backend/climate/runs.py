"""Keep a record of every data job, including the ones that fail."""

from contextlib import contextmanager

from django.utils import timezone

from .models import DataRun


@contextmanager
def recorded(job: str):
    """Record a job. A failure is saved with its reason and then raised again."""
    run = DataRun.objects.create(job=job)
    try:
        yield run
    except Exception as error:
        run.status = DataRun.Status.FAILED
        run.message = f"{type(error).__name__}: {error}"[:2000]
        raise
    else:
        run.status = DataRun.Status.DONE
    finally:
        run.finished_at = timezone.now()
        run.save()
