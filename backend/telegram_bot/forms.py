from django import forms

from advisories.languages import LANGUAGES
from geo.models import Woreda

VOICE_TYPES = {".mp3", ".m4a", ".ogg", ".opus", ".wav"}


class AgentForm(forms.Form):
    name = forms.CharField(label="Name of the development agent", max_length=120)
    woreda = forms.ModelChoiceField(label="Woreda", queryset=Woreda.objects.none())

    def __init__(self, *args, officer, **kwargs):
        super().__init__(*args, **kwargs)
        woredas = officer.woredas()
        self.fields["woreda"].queryset = woredas
        self.fields["woreda"].empty_label = None if len(woredas) == 1 else "Choose one"


class PassOnForm(forms.Form):
    passed_to = forms.CharField(label="To which office or person?", max_length=200)


class VoiceForm(forms.Form):
    language = forms.ChoiceField(choices=LANGUAGES.items())
    file = forms.FileField(label="Recording")

    def clean_file(self):
        file = self.cleaned_data["file"]
        if not any(file.name.lower().endswith(ending) for ending in VOICE_TYPES):
            raise forms.ValidationError("Use an MP3, M4A, OGG or WAV recording.")
        if file.size > 3_000_000:
            raise forms.ValidationError("This recording is over 3 MB. About 30 seconds is enough.")
        return file
