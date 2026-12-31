from django import forms

from advisories.languages import LANGUAGES
from geo.models import Kebele, Woreda

from .models import Farmer, Household
from .phones import InvalidPhone, normalise


class RegistrationForm(forms.Form):
    """A farmer who agrees to get messages. It can't be saved without that."""

    phone = forms.CharField(
        label="Mobile number",
        max_length=25,
        widget=forms.TextInput(attrs={"inputmode": "tel", "autocomplete": "off"}),
        help_text="For example 0911 234567",
    )
    language = forms.ChoiceField(
        label="Language of the messages", choices=LANGUAGES.items(), widget=forms.RadioSelect
    )
    woreda = forms.ModelChoiceField(label="Woreda", queryset=Woreda.objects.none())
    kebele = forms.CharField(
        label="Kebele", max_length=120, widget=forms.TextInput(attrs={"list": "kebeles"})
    )
    name = forms.CharField(label="Name", max_length=120, required=False, help_text="Optional")
    gender = forms.ChoiceField(
        label="Woman or man",
        choices=[("", "Not asked"), *Farmer.Gender.choices],
        required=False,
        help_text="Optional. It shows whether women are reached.",
    )
    youth = forms.ChoiceField(
        label="15 to 29 years old",
        choices=[("", "Not asked"), ("yes", "Yes"), ("no", "No")],
        required=False,
        help_text="Optional. It shows whether young people are reached.",
    )
    agreed = forms.BooleanField(
        label="I read this to the farmer in their language, and they agreed.",
        error_messages={"required": "The farmer has to agree before you can save."},
    )

    def __init__(self, *args, officer, household: Household | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        woredas = officer.woredas()
        self.fields["woreda"].queryset = woredas
        self.fields["woreda"].empty_label = None if len(woredas) == 1 else "Choose one"
        self.kebeles = Kebele.objects.filter(woreda__in=woredas).values_list("name_en", flat=True)
        self.kebeles = list(self.kebeles.distinct().order_by("name_en")[:200])
        if household:
            del self.fields["woreda"], self.fields["kebele"]

    def clean_phone(self):
        try:
            return normalise(self.cleaned_data["phone"])
        except InvalidPhone as problem:
            raise forms.ValidationError(str(problem)) from None

    def clean_youth(self):
        return {"yes": True, "no": False}.get(self.cleaned_data["youth"])


class ImportForm(forms.Form):
    file = forms.FileField(label="CSV file")

    def clean_file(self):
        file = self.cleaned_data["file"]
        if file.size > 2_000_000:
            raise forms.ValidationError("This file is over 2 MB. Split it into smaller ones.")
        return file
