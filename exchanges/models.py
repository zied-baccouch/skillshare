from django.conf import settings
from django.db import models
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone

from skills.models import Skill


class ExchangeQuerySet(models.QuerySet):
    def for_user(self, user):
        return self.filter(Q(sender=user) | Q(receiver=user))


class ExchangeRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "En attente"
        ACCEPTED = "accepted", "Acceptée"
        DECLINED = "declined", "Refusée"
        CANCELLED = "cancelled", "Annulée"
        COMPLETED = "completed", "Terminée"

    STATUS_COLORS = {
        Status.PENDING: "warning",
        Status.ACCEPTED: "success",
        Status.DECLINED: "danger",
        Status.CANCELLED: "secondary",
        Status.COMPLETED: "primary",
    }

    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                               related_name="sent_exchanges", verbose_name="Demandeur")
    receiver = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                 related_name="received_exchanges", verbose_name="Destinataire")
    offered_skill = models.ForeignKey(Skill, on_delete=models.CASCADE, related_name="+",
                                      verbose_name="Compétence proposée",
                                      help_text="Ce que vous enseignez en échange.")
    requested_skill = models.ForeignKey(Skill, on_delete=models.CASCADE, related_name="+",
                                        verbose_name="Compétence demandée",
                                        help_text="Ce que vous souhaitez apprendre.")
    message = models.TextField("Message", blank=True)
    response_message = models.TextField("Réponse", blank=True)
    status = models.CharField("Statut", max_length=12, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    responded_at = models.DateTimeField(null=True, blank=True)

    objects = ExchangeQuerySet.as_manager()

    class Meta:
        verbose_name = "Demande d'échange"
        verbose_name_plural = "Demandes d'échange"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.sender} ⇄ {self.receiver} : {self.offered_skill} / {self.requested_skill}"

    def get_absolute_url(self):
        return reverse("exchanges:detail", args=[self.pk])

    @property
    def status_color(self):
        return self.STATUS_COLORS.get(self.status, "secondary")

    def is_participant(self, user):
        return user.pk in (self.sender_id, self.receiver_id)

    def other_party(self, user):
        return self.receiver if user.pk == self.sender_id else self.sender

    def set_status(self, status, response_message=""):
        self.status = status
        if response_message:
            self.response_message = response_message
        if status in (self.Status.ACCEPTED, self.Status.DECLINED):
            self.responded_at = timezone.now()
        self.save()
