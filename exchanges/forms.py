from django import forms

from skills.models import Skill, UserSkill
from users.forms import BootstrapFormMixin

from .models import ExchangeRequest


class ExchangeRequestForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = ExchangeRequest
        fields = ("requested_skill", "offered_skill", "message")
        widgets = {"message": forms.Textarea(attrs={
            "rows": 4, "placeholder": "Présentez-vous et expliquez ce que vous aimeriez apprendre...",
        })}

    def __init__(self, *args, sender, receiver, **kwargs):
        self.sender = sender
        self.receiver = receiver
        super().__init__(*args, **kwargs)
        self.fields["requested_skill"].queryset = Skill.objects.filter(
            user_skills__user=receiver, user_skills__kind=UserSkill.Kind.OFFER
        ).distinct()
        self.fields["offered_skill"].queryset = Skill.objects.filter(
            user_skills__user=sender, user_skills__kind=UserSkill.Kind.OFFER
        ).distinct()
        self.fields["requested_skill"].label = f"Je veux apprendre (enseigné par {receiver.username})"
        self.fields["offered_skill"].label = "En échange, j'enseigne"

    def clean(self):
        cleaned = super().clean()
        if self.sender == self.receiver:
            raise forms.ValidationError("Vous ne pouvez pas vous envoyer une demande à vous-même.")
        duplicate = ExchangeRequest.objects.filter(
            sender=self.sender, receiver=self.receiver,
            requested_skill=cleaned.get("requested_skill"), offered_skill=cleaned.get("offered_skill"),
            status__in=[ExchangeRequest.Status.PENDING, ExchangeRequest.Status.ACCEPTED],
        )
        if duplicate.exists():
            raise forms.ValidationError("Une demande identique est déjà en cours avec cet utilisateur.")
        return cleaned

    def save(self, commit=True):
        obj = super().save(commit=False)
        obj.sender = self.sender
        obj.receiver = self.receiver
        if commit:
            obj.save()
        return obj


class ResponseForm(BootstrapFormMixin, forms.Form):
    response_message = forms.CharField(
        label="Message (facultatif)", required=False,
        widget=forms.Textarea(attrs={"rows": 2, "placeholder": "Un mot pour l'autre personne..."}),
    )
