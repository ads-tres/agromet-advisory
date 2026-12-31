from django import forms
from django.contrib.auth.forms import AuthenticationForm

from advisories.languages import LANGUAGES
from advisories.models import Batch
from advisories.workflow import NotAllowed, clean_words
from config.clock import today
from geo.models import Woreda

from .throttle import minutes_to_wait


class LoginForm(AuthenticationForm):
    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": "That name and password don't match. Check both and try again.",
    }

    def clean(self):
        wait = minutes_to_wait(
            self.cleaned_data.get("username", ""), self.request.META.get("REMOTE_ADDR")
        )
        if wait:
            minutes = "1 minute" if wait == 1 else f"{wait} minutes"
            raise forms.ValidationError(f"Too many wrong tries. Wait {minutes}, then try again.")
        return super().clean()


class WordsForm(forms.Form):
    """The words of a message, one box for each language."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for language, name in LANGUAGES.items():
            self.fields[language] = forms.CharField(
                label=name, widget=forms.Textarea(attrs={"rows": 4, "lang": language})
            )

    def clean(self):
        cleaned = super().clean()
        for language in LANGUAGES:
            if language in cleaned:
                try:
                    cleaned[language] = clean_words(cleaned[language], language)
                except NotAllowed as error:
                    self.add_error(language, str(error).split(": ", 1)[-1])
        return cleaned


class WarningForm(WordsForm):
    """An official warning. The source and its reference can't be left out."""

    topic = forms.ChoiceField(label="What is it about?", choices=Batch.Topic.choices)
    source = forms.CharField(
        label="Which office issued it?",
        max_length=200,
        help_text="For example: Oromia Bureau of Agriculture",
    )
    reference = forms.CharField(
        label="Letter number, bulletin or link",
        max_length=300,
        help_text="So that anyone can check it later",
    )
    start = forms.DateField(label="From", widget=forms.DateInput(attrs={"type": "date"}))
    end = forms.DateField(label="Until", widget=forms.DateInput(attrs={"type": "date"}))
    woredas = forms.ModelMultipleChoiceField(
        label="Which woredas?",
        queryset=Woreda.objects.none(),
        widget=forms.CheckboxSelectMultiple,
        error_messages={"required": "Choose at least one woreda."},
    )

    field_order = ["topic", "source", "reference", "start", "end", "woredas"]

    def __init__(self, *args, officer, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["woredas"].queryset = officer.woredas()
        self.fields["start"].initial = self.fields["end"].initial = today()

    def clean(self):
        cleaned = super().clean()
        start, end = cleaned.get("start"), cleaned.get("end")
        if start and end and end < start:
            self.add_error("end", "This is before the first day.")
        return cleaned


class RejectForm(forms.Form):
    reason = forms.CharField(max_length=300)
