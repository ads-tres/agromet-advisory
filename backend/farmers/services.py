"""Register, stop, export and delete farmers. Every way in and out goes through here."""

from dataclasses import dataclass

from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone

from audit.models import record
from geo.models import Kebele, Woreda

from .models import Consent, ConsentText, Farmer, Household, Leaving
from .phones import normalise

# What a farmer can send to stop. Compared without capitals or punctuation.
STOP_WORDS = {"stop", "አቁም", "dhaabi", "dhaabii", "dhaabaa"}


class NotRegistered(Exception):
    """The farmer can't be registered. The message says why, without the number."""


@dataclass
class NewFarmer:
    phone: str
    language: str
    woreda: Woreda
    kebele: str
    name: str = ""
    gender: str = ""
    is_youth: bool | None = None


def consent_text(language: str) -> ConsentText:
    text = ConsentText.objects.filter(language=language).first()
    if text is None:
        raise NotRegistered("The consent text isn't loaded. Run load_consent_texts.")
    return text


def _kebele(woreda: Woreda, name: str) -> Kebele:
    name = " ".join(name.split())
    if not name:
        raise NotRegistered("The kebele is missing.")
    found = Kebele.objects.filter(woreda=woreda, name_en__iexact=name).first()
    return found or Kebele.objects.create(woreda=woreda, name_en=name)


@transaction.atomic
def register(
    new: NewFarmer,
    how: str,
    user=None,
    household: Household | None = None,
    agreed_to: ConsentText | None = None,
) -> Farmer:
    """Save a farmer who has agreed. Someone who stopped before can agree again."""
    phone = normalise(new.phone)
    agreed_to = agreed_to or consent_text(new.language)
    farmer = Farmer.objects.with_phone(phone).first()
    if farmer and farmer.consent:
        raise NotRegistered("This phone number is already registered.")
    if farmer is None:
        if household is None:
            household = Household.objects.create(kebele=_kebele(new.woreda, new.kebele))
        elif household.farmers.count() >= Household.MOST_PEOPLE:
            raise NotRegistered("This household already has two phone numbers.")
        farmer = Farmer(household=household)
        farmer.phone = phone
    farmer.name = " ".join(new.name.split())
    farmer.language, farmer.gender, farmer.is_youth = new.language, new.gender, new.is_youth
    try:
        with transaction.atomic():
            farmer.save()
    except IntegrityError as error:  # someone else registered the number just now
        raise NotRegistered("This phone number is already registered.") from error
    Consent.objects.create(
        farmer=farmer, text=agreed_to, given_at=timezone.now(), how=how, recorded_by=user
    )
    record(
        user,
        "farmer.registered",
        f"Registered farmer {farmer.pk} in {farmer.woreda}",
        farmer=farmer.pk,
        how=how,
    )
    return farmer


@transaction.atomic
def stop(farmer: Farmer, how: str, user=None) -> bool:
    """End all messages at once. False when the farmer had already stopped."""
    changed = farmer.consents.filter(withdrawn_at__isnull=True).update(
        withdrawn_at=timezone.now(), withdrawn_how=how
    )
    if changed:
        record(
            user,
            "farmer.stopped",
            f"Farmer {farmer.pk} in {farmer.woreda} stopped the messages",
            farmer=farmer.pk,
            how=how,
        )
    return bool(changed)


def is_stop_word(text: str) -> bool:
    return "".join(letter for letter in text if letter.isalpha()).lower() in STOP_WORDS


def export(farmer: Farmer, user) -> dict:
    """Everything we keep about one farmer, for the farmer."""
    record(
        user,
        "farmer.exported",
        f"Exported the data of farmer {farmer.pk} in {farmer.woreda}",
        farmer=farmer.pk,
    )
    return {
        "phone": farmer.phone,
        "name": farmer.name,
        "language": farmer.get_language_display(),
        "woreda": farmer.woreda.name_en,
        "kebele": farmer.household.kebele.name_en,
        "gender": farmer.get_gender_display() or None,
        "is_youth": farmer.is_youth,
        "registered": farmer.created_at.isoformat(),
        "consents": [
            {
                "agreed_to": consent.text.text,
                "given": consent.given_at.isoformat(),
                "how": consent.get_how_display(),
                "withdrawn": consent.withdrawn_at.isoformat() if consent.withdrawn_at else None,
            }
            for consent in farmer.consents.select_related("text")
        ],
    }


@transaction.atomic
def delete(farmer: Farmer, user) -> None:
    """Remove everything about a farmer. Only a count per woreda and month stays."""
    woreda, number, household = farmer.woreda, farmer.pk, farmer.household
    farmer.delete()
    if not household.farmers.exists():
        household.delete()
    count, _ = Leaving.objects.get_or_create(
        woreda=woreda, month=timezone.localdate().replace(day=1)
    )
    Leaving.objects.filter(pk=count.pk).update(count=F("count") + 1)
    record(user, "farmer.deleted", f"Deleted the data of farmer {number} in {woreda}")
