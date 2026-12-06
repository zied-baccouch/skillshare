from django.conf import settings
from django.db import models
from django.db.models import Count, OuterRef, Q, Subquery
from django.utils import timezone

from learning_sessions.models import LearningSession

from .services import are_friends


class ConversationQuerySet(models.QuerySet):
    def for_user(self, user):
        return self.filter(Q(user_a=user) | Q(user_b=user))

    def with_inbox_data(self, user):
        last = Message.objects.filter(conversation=OuterRef("pk")).order_by("-id")
        return self.annotate(
            unread=Count(
                "messages",
                filter=Q(messages__read_at__isnull=True, messages__is_system=False)
                & ~Q(messages__sender_id=user.pk),
            ),
            last_body=Subquery(last.values("body")[:1]),
            last_at=Subquery(last.values("created_at")[:1]),
            last_sender_id=Subquery(last.values("sender_id")[:1]),
        ).select_related("user_a__profile", "user_b__profile", "session")


class Conversation(models.Model):
    class Kind(models.TextChoices):
        DIRECT = "direct", "Discussion privée"
        SESSION = "session", "Discussion de séance"

    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.DIRECT)
    user_a = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    user_b = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    session = models.OneToOneField(LearningSession, on_delete=models.CASCADE, null=True, blank=True,
                                   related_name="conversation")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(default=timezone.now)

    objects = ConversationQuerySet.as_manager()

    class Meta:
        verbose_name = "Discussion"
        verbose_name_plural = "Discussions"
        ordering = ["-updated_at"]
        constraints = [
            models.UniqueConstraint(fields=["user_a", "user_b"], condition=Q(kind="direct"),
                                    name="unique_direct_conversation"),
        ]

    def __str__(self):
        if self.kind == self.Kind.SESSION:
            return f"Séance : {self.session}"
        return f"{self.user_a} ⇄ {self.user_b}"

    # --- creation helpers -------------------------------------------------
    @classmethod
    def get_or_create_direct(cls, user1, user2):
        a, b = sorted([user1, user2], key=lambda u: u.pk)
        return cls.objects.get_or_create(kind=cls.Kind.DIRECT, user_a=a, user_b=b)

    @classmethod
    def get_or_create_for_session(cls, session):
        conv, created = cls.objects.get_or_create(
            session=session,
            defaults={"kind": cls.Kind.SESSION, "user_a": session.exchange.sender, "user_b": session.exchange.receiver},
        )
        if created:
            Message.system(conv, f"🟢 La séance « {session.topic} » a commencé. Bonne séance à tous les deux !")
        return conv, created

    # --- permissions --------------------------------------------------------
    def is_participant(self, user):
        return user.pk in (self.user_a_id, self.user_b_id)

    def other(self, user):
        return self.user_b if user.pk == self.user_a_id else self.user_a

    def can_write(self, user):
        if not self.is_participant(user):
            return False
        if self.kind == self.Kind.SESSION:
            return self.session.chat_open
        return are_friends(self.user_a, self.user_b)

    def write_blocked_reason(self, user=None):
        if self.kind == self.Kind.SESSION:
            return "La discussion de cette séance est fermée."
        return "Vous n'êtes plus amis : la discussion est en lecture seule."


class Message(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True,
                               related_name="chat_messages")
    body = models.TextField(max_length=2000)
    is_system = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["id"]
        indexes = [models.Index(fields=["conversation", "id"])]

    def __str__(self):
        return self.body[:50]

    @classmethod
    def system(cls, conversation, body):
        msg = cls.objects.create(conversation=conversation, body=body, is_system=True)
        Conversation.objects.filter(pk=conversation.pk).update(updated_at=timezone.now())
        return msg

    def as_json(self, user):
        local = timezone.localtime(self.created_at)
        return {
            "id": self.pk,
            "body": self.body,
            "is_system": self.is_system,
            "is_mine": self.sender_id == user.pk,
            "sender": self.sender.profile.display_name if self.sender_id else "",
            "time": local.strftime("%H:%M"),
            "date": local.strftime("%d/%m/%Y"),
            "read": self.read_at is not None,
        }
