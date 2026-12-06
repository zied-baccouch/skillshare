from django import forms
from django.utils import timezone

from users.forms import BootstrapFormMixin

from .models import LearningSession, Review


class SessionForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = LearningSession
        fields = ("topic", "scheduled_at", "duration_minutes", "mode", "location", "notes")
        widgets = {
            "scheduled_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
            "notes": forms.Textarea(attrs={"rows": 3}),
            "location": forms.TextInput(attrs={"placeholder": "Adresse, salle, ou lien Meet / Zoom"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["scheduled_at"].input_formats = ["%Y-%m-%dT%H:%M"]

    def clean_scheduled_at(self):
        value = self.cleaned_data["scheduled_at"]
        if value <= timezone.now():
            raise forms.ValidationError("La séance doit être planifiée dans le futur.")
        return value


class CancelForm(BootstrapFormMixin, forms.Form):
    reason = forms.CharField(label="Motif (facultatif)", required=False, max_length=255)


class ReviewForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Review
        fields = ("rating", "comment")
        widgets = {"comment": forms.Textarea(attrs={"rows": 3, "placeholder": "Comment s'est passée la séance ?"})}
