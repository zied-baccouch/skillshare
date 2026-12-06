from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import models
from django.db.models import Count, Q
from django.utils.text import slugify


class Category(models.Model):
    name = models.CharField("Nom", max_length=80, unique=True)
    slug = models.SlugField(max_length=80, unique=True, blank=True)
    icon = models.CharField("Icône Bootstrap", max_length=40, default="bi-lightbulb",
                            help_text="Nom d'icône Bootstrap Icons, ex. bi-code-slash")

    class Meta:
        verbose_name = "Catégorie"
        verbose_name_plural = "Catégories"
        ordering = ["name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


class SkillQuerySet(models.QuerySet):
    def with_counts(self):
        return self.annotate(
            teacher_count=Count("user_skills", filter=Q(user_skills__kind=UserSkill.Kind.OFFER), distinct=True),
            learner_count=Count("user_skills", filter=Q(user_skills__kind=UserSkill.Kind.WANT), distinct=True),
        )

    def popular(self):
        return self.with_counts().annotate(total=Count("user_skills")).filter(total__gt=0).order_by("-total", "name")


class Skill(models.Model):
    name = models.CharField("Nom", max_length=100, unique=True)
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True,
                                 related_name="skills", verbose_name="Catégorie")
    description = models.TextField("Description", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = SkillQuerySet.as_manager()

    class Meta:
        verbose_name = "Compétence"
        verbose_name_plural = "Compétences"
        ordering = ["name"]

    def __str__(self):
        return self.name


class UserSkillQuerySet(models.QuerySet):
    def matches_for(self, user):
        """
        Users who teach something `user` wants to learn AND want to learn
        something `user` teaches. Each returned user gets two extra
        attributes: `can_teach_me` and `wants_from_me` (lists of Skill).
        """
        User = get_user_model()
        my_wants = set(self.filter(user=user, kind=UserSkill.Kind.WANT).values_list("skill_id", flat=True))
        my_offers = set(self.filter(user=user, kind=UserSkill.Kind.OFFER).values_list("skill_id", flat=True))
        if not my_wants or not my_offers:
            return []

        candidates = (
            User.objects.exclude(pk=user.pk)
            .filter(user_skills__kind=UserSkill.Kind.OFFER, user_skills__skill_id__in=my_wants)
            .filter(user_skills__kind=UserSkill.Kind.WANT, user_skills__skill_id__in=my_offers)
            .distinct()
            .select_related("profile")
            .prefetch_related("user_skills__skill")
        )
        results = []
        for candidate in candidates:
            skills = list(candidate.user_skills.all())
            candidate.can_teach_me = [us.skill for us in skills if us.kind == UserSkill.Kind.OFFER and us.skill_id in my_wants]
            candidate.wants_from_me = [us.skill for us in skills if us.kind == UserSkill.Kind.WANT and us.skill_id in my_offers]
            results.append(candidate)
        results.sort(key=lambda u: len(u.can_teach_me) + len(u.wants_from_me), reverse=True)
        return results


class UserSkill(models.Model):
    class Kind(models.TextChoices):
        OFFER = "offer", "Je maîtrise (je peux enseigner)"
        WANT = "want", "Je veux apprendre"

    class Level(models.TextChoices):
        BEGINNER = "beginner", "Débutant"
        INTERMEDIATE = "intermediate", "Intermédiaire"
        ADVANCED = "advanced", "Avancé"
        EXPERT = "expert", "Expert"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="user_skills")
    skill = models.ForeignKey(Skill, on_delete=models.CASCADE, related_name="user_skills", verbose_name="Compétence")
    kind = models.CharField("Type", max_length=10, choices=Kind.choices)
    level = models.CharField("Niveau", max_length=15, choices=Level.choices, default=Level.BEGINNER)
    description = models.TextField("Détails", blank=True,
                                   help_text="Ce que vous savez faire, ou ce que vous souhaitez apprendre.")
    created_at = models.DateTimeField(auto_now_add=True)

    objects = UserSkillQuerySet.as_manager()

    class Meta:
        verbose_name = "Compétence d'un utilisateur"
        verbose_name_plural = "Compétences des utilisateurs"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "skill", "kind"], name="unique_user_skill_kind"),
        ]

    def __str__(self):
        return f"{self.user.username} – {self.skill} ({self.get_kind_display()})"

    @property
    def is_offer(self):
        return self.kind == self.Kind.OFFER
