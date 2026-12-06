from django import forms

from users.forms import BootstrapFormMixin

from .models import Category, Skill, UserSkill


class UserSkillForm(BootstrapFormMixin, forms.ModelForm):
    """
    Lets the user pick an existing skill by name, or create a new one
    on the fly (the name is matched case-insensitively).
    """

    skill_name = forms.CharField(
        label="Compétence", max_length=100,
        widget=forms.TextInput(attrs={"list": "skill-options", "autocomplete": "off",
                                      "placeholder": "ex. Python, Photoshop, Guitare..."}),
    )
    category = forms.ModelChoiceField(
        label="Catégorie (pour une nouvelle compétence)", queryset=Category.objects.all(), required=False,
    )

    class Meta:
        model = UserSkill
        fields = ("kind", "level", "description")
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields["skill_name"].initial = self.instance.skill.name
            self.fields["category"].initial = self.instance.skill.category_id
        self.order_fields(["skill_name", "category", "kind", "level", "description"])

    def clean(self):
        cleaned = super().clean()
        name = (cleaned.get("skill_name") or "").strip()
        kind = cleaned.get("kind")
        if not name or not kind:
            return cleaned
        existing = Skill.objects.filter(name__iexact=name).first()
        if existing:
            duplicate = UserSkill.objects.filter(user=self.user, skill=existing, kind=kind).exclude(pk=self.instance.pk)
            if duplicate.exists():
                raise forms.ValidationError("Vous avez déjà ajouté cette compétence dans cette liste.")
        cleaned["skill_obj"] = existing
        cleaned["skill_name"] = name
        return cleaned

    def save(self, commit=True):
        skill = self.cleaned_data.get("skill_obj")
        if skill is None:
            skill = Skill.objects.create(name=self.cleaned_data["skill_name"], category=self.cleaned_data.get("category"))
        elif skill.category is None and self.cleaned_data.get("category"):
            skill.category = self.cleaned_data["category"]
            skill.save(update_fields=["category"])
        obj = super().save(commit=False)
        obj.user = self.user
        obj.skill = skill
        if commit:
            obj.save()
        return obj


class SkillSearchForm(BootstrapFormMixin, forms.Form):
    q = forms.CharField(label="Recherche", required=False,
                        widget=forms.TextInput(attrs={"placeholder": "Compétence, nom, ville..."}))
    category = forms.ModelChoiceField(label="Catégorie", queryset=Category.objects.all(), required=False,
                                      empty_label="Toutes les catégories")
    kind = forms.ChoiceField(label="Type", required=False,
                             choices=[("", "Enseigne ou apprend")] + list(UserSkill.Kind.choices))
    level = forms.ChoiceField(label="Niveau", required=False,
                              choices=[("", "Tous les niveaux")] + list(UserSkill.Level.choices))
    city = forms.CharField(label="Ville", required=False, widget=forms.TextInput(attrs={"placeholder": "Ville"}))
