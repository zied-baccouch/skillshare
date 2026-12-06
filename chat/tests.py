from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from exchanges.models import ExchangeRequest
from learning_sessions.models import LearningSession
from skills.models import Skill, UserSkill

from .models import Conversation, Message
from .services import are_friends, friends_of


class ChatTests(TestCase):
    def setUp(self):
        self.amine = User.objects.create_user("amine", password="x")
        self.sarra = User.objects.create_user("sarra", password="x")
        self.mallory = User.objects.create_user("mallory", password="x")
        self.python = Skill.objects.create(name="Python")
        self.photoshop = Skill.objects.create(name="Photoshop")
        UserSkill.objects.create(user=self.amine, skill=self.python, kind=UserSkill.Kind.OFFER)
        UserSkill.objects.create(user=self.sarra, skill=self.photoshop, kind=UserSkill.Kind.OFFER)
        self.exchange = ExchangeRequest.objects.create(
            sender=self.amine, receiver=self.sarra, offered_skill=self.python, requested_skill=self.photoshop
        )

    def accept(self):
        self.client.force_login(self.sarra)
        self.client.post(reverse("exchanges:accept", args=[self.exchange.pk]))

    # ---- friends ----
    def test_not_friends_while_pending(self):
        self.assertFalse(are_friends(self.amine, self.sarra))
        self.client.force_login(self.amine)
        response = self.client.get(reverse("chat:start", args=["sarra"]))
        self.assertRedirects(response, reverse("users:profile", args=["sarra"]))
        self.assertFalse(Conversation.objects.exists())

    def test_accepting_makes_friends_and_opens_conversation(self):
        self.accept()
        self.assertTrue(are_friends(self.amine, self.sarra))
        self.assertEqual(list(friends_of(self.amine)), [self.sarra])
        conv = Conversation.objects.get()
        self.assertTrue(conv.messages.filter(is_system=True).exists())
        response = self.client.get(reverse("chat:friends"))
        self.assertContains(response, "amine")

    def test_declined_exchange_is_not_friendship(self):
        self.exchange.set_status(ExchangeRequest.Status.DECLINED)
        self.assertFalse(are_friends(self.amine, self.sarra))

    # ---- direct chat ----
    def test_send_and_poll_messages(self):
        self.accept()
        conv = Conversation.objects.get()
        self.client.force_login(self.amine)
        r = self.client.post(reverse("chat:send", args=[conv.pk]), {"body": "Salut <b>Sarra</b>"})
        self.assertEqual(r.status_code, 201)

        self.client.force_login(self.sarra)
        self.assertEqual(self.client.get(reverse("users:dashboard")).context["unread_message_count"], 1)
        data = self.client.get(reverse("chat:messages", args=[conv.pk])).json()
        bodies = [m["body"] for m in data["messages"]]
        self.assertIn("Salut <b>Sarra</b>", bodies)  # raw text; the JS renders it with textContent
        self.assertEqual(self.client.get(reverse("users:dashboard")).context["unread_message_count"], 0)

        # polling with ?after only returns newer messages
        last_id = data["messages"][-1]["id"]
        self.assertEqual(self.client.get(reverse("chat:messages", args=[conv.pk]), {"after": last_id}).json()["messages"], [])

        # Amine now sees his message as read
        self.client.force_login(self.amine)
        self.assertEqual(self.client.get(reverse("chat:messages", args=[conv.pk])).json()["read_up_to"], last_id)

    def test_outsider_cannot_read_or_write(self):
        self.accept()
        conv = Conversation.objects.get()
        self.client.force_login(self.mallory)
        self.assertEqual(self.client.get(reverse("chat:messages", args=[conv.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse("chat:send", args=[conv.pk]), {"body": "hi"}).status_code, 403)
        self.assertEqual(self.client.get(reverse("chat:conversation", args=[conv.pk])).status_code, 403)

    def test_empty_message_rejected(self):
        self.accept()
        conv = Conversation.objects.get()
        self.assertEqual(self.client.post(reverse("chat:send", args=[conv.pk]), {"body": "   "}).status_code, 400)

    def test_read_only_after_friendship_ends(self):
        self.accept()
        conv = Conversation.objects.get()
        self.exchange.set_status(ExchangeRequest.Status.CANCELLED)
        self.client.force_login(self.amine)
        self.assertEqual(self.client.post(reverse("chat:send", args=[conv.pk]), {"body": "hi"}).status_code, 403)
        self.assertEqual(self.client.get(reverse("chat:conversation", args=[conv.pk])).status_code, 200)

    # ---- session chat ----
    def make_session(self, delta, status=LearningSession.Status.CONFIRMED):
        self.accept()
        return LearningSession.objects.create(
            exchange=self.exchange, proposed_by=self.amine, topic="Calques",
            scheduled_at=timezone.now() + delta, status=status,
        )

    def test_session_chat_closed_before_start(self):
        session = self.make_session(timedelta(hours=2))
        self.client.force_login(self.amine)
        response = self.client.get(reverse("learning_sessions:detail", args=[session.pk]))
        self.assertContains(response, "data-countdown")
        self.assertFalse(Conversation.objects.filter(session=session).exists())

    def test_session_chat_opens_when_session_starts(self):
        session = self.make_session(-timedelta(minutes=5))
        self.client.force_login(self.amine)
        response = self.client.get(reverse("learning_sessions:detail", args=[session.pk]))
        self.assertContains(response, "data-chat")
        conv = Conversation.objects.get(session=session)
        self.assertEqual(conv.kind, Conversation.Kind.SESSION)
        r = self.client.post(reverse("chat:send", args=[conv.pk]), {"body": "On commence !"})
        self.assertEqual(r.status_code, 201)

    def test_unconfirmed_session_has_no_chat(self):
        session = self.make_session(-timedelta(minutes=5), status=LearningSession.Status.PROPOSED)
        self.assertFalse(session.chat_open)

    def test_pages_render(self):
        self.accept()
        conv = Conversation.objects.get()
        Message.objects.create(conversation=conv, sender=self.amine, body="hey")
        for url in [reverse("chat:friends"), reverse("chat:inbox"), reverse("chat:conversation", args=[conv.pk]),
                    reverse("users:dashboard"), reverse("users:profile", args=["amine"])]:
            self.assertEqual(self.client.get(url).status_code, 200, url)
