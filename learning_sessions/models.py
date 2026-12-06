from datetime import timedelta

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone

from exchanges.models import ExchangeRequest


class SessionQuerySet(models.QuerySet):
    def for_user(self, user):
        return self.filter(Q(exchange__sender=user) | Q(exchange__receiver=user)).select_related(
            "exchange__sender", "exchange__receiver", "exchange__offered_skill",
            "exchange__requested_skill", "proposed_by",
        )

    def awaiting_confirmation_by(self, user):
        """Sessions proposed by the other participant that `user` must confirm."""
        return self.filter(
            Q(exchange__sender=user) | Q(exchange__receiver=user),
            status=LearningSession.Status.PROPOSED,
            scheduled_at__gte=timezone.now(),
        ).exclude(proposed_by=user)


class LearningSession(models.Model):
    class Status(models.TextChoices):
        PROPOSED = "proposed", "Proposée"
        CONFIRMED = "confirmed", "Confirmée"
        CANCELLED = "cancelled", "Annulée"
        COMPLETED = "completed", "Terminée"

    class Mode(models.TextChoices):
        ONLINE = "online", "En ligne"
        IN_PERSON = "in_person", "En présentiel"

    STATUS_COLORS = {
        Status.PROPOSED: "warning",
        Status.CONFIRMED: "success",
        Status.CANCELLED: "secondary",
        Status.COMPLETED: "primary",
    }

    exchange = models.ForeignKey(ExchangeRequest, on_delete=models.CASCADE, related_name="sessions",
                                 verbose_name="Échange")
    proposed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                    related_name="proposed_sessions", verbose_name="Proposée par")
    topic = models.CharField("Sujet de la séance", max_length=150)
    scheduled_at = models.DateTimeField("Date et heure")
    duration_minutes = models.PositiveIntegerField(
        "Durée (minutes)", default=60, validators=[MinValueValidator(15), MaxValueValidator(480)]
    )
    mode = models.CharField("Format", max_length=12, choices=Mode.choices, default=Mode.ONLINE)
    location = models.CharField("Lieu ou lien de visio", max_length=255, blank=True)
    notes = models.TextField("Notes", blank=True)
    status = models.CharField("Statut", max_length=12, choices=Status.choices, default=Status.PROPOSED)
    cancel_reason = models.CharField("Motif d'annulation", max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = SessionQuerySet.as_manager()

    class Meta:
        verbose_name = "Séance d'apprentissage"
        verbose_name_plural = "Séances d'apprentissage"
        ordering = ["scheduled_at"]

    def __str__(self):
        return f"{self.topic} – {self.scheduled_at:%d/%m/%Y %H:%M}"

    def get_absolute_url(self):
        return reverse("learning_sessions:detail", args=[self.pk])

    @property
    def status_color(self):
        return self.STATUS_COLORS.get(self.status, "secondary")

    @property
    def ends_at(self):
        return self.scheduled_at + timedelta(minutes=self.duration_minutes)

    @property
    def is_past(self):
        return self.scheduled_at <= timezone.now()

    @property
    def participants(self):
        return [self.exchange.sender, self.exchange.receiver]

    def is_participant(self, user):
        return self.exchange.is_participant(user)

    @property
    def chat_open(self):
        """The session chat opens when the (confirmed) session starts and stays open afterwards."""
        return self.status in (self.Status.CONFIRMED, self.Status.COMPLETED) and self.is_past

    def can_confirm(self, user):
        return self.status == self.Status.PROPOSED and user != self.proposed_by and not self.is_past

    def can_cancel(self, user):
        return self.status in (self.Status.PROPOSED, self.Status.CONFIRMED) and not self.is_past

    def can_complete(self, user):
        return self.status == self.Status.CONFIRMED and self.is_past

    def can_review(self, user):
        return self.status == self.Status.COMPLETED and not self.reviews.filter(reviewer=user).exists()


class Review(models.Model):
    session = models.ForeignKey(LearningSession, on_delete=models.CASCADE, related_name="reviews")
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                 related_name="reviews_given")
    reviewee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                 related_name="reviews_received")
    rating = models.PositiveSmallIntegerField(
        "Note", validators=[MinValueValidator(1), MaxValueValidator(5)],
        choices=[(i, f"{i} / 5") for i in range(5, 0, -1)],
    )
    comment = models.TextField("Commentaire", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Évaluation"
        verbose_name_plural = "Évaluations"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["session", "reviewer"], name="one_review_per_session_per_user"),
        ]

    def __str__(self):
        return f"{self.reviewer} → {self.reviewee} : {self.rating}/5"

    @property
    def stars(self):
        return range(self.rating)

    @property
    def empty_stars(self):
        return range(5 - self.rating)
