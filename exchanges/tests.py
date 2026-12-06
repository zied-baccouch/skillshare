from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from learning_sessions.models import LearningSession, Review
from skills.models import Skill, UserSkill

from .models import ExchangeRequest


class ExchangeFlowTests(TestCase):
    """Full flow: request → accept → schedule → confirm → complete → review."""

    def setUp(self):
        self.amine = User.objects.create_user("amine", password="pass12345!")
        self.sarra = User.objects.create_user("sarra", password="pass12345!")
        self.mallory = User.objects.create_user("mallory", password="pass12345!")
        self.python = Skill.objects.create(name="Python")
        self.photoshop = Skill.objects.create(name="Photoshop")
        UserSkill.objects.create(user=self.amine, skill=self.python, kind=UserSkill.Kind.OFFER)
        UserSkill.objects.create(user=self.sarra, skill=self.photoshop, kind=UserSkill.Kind.OFFER)

    def login(self, user):
        self.client.force_login(user)

    def send_request(self):
        self.login(self.amine)
        self.client.post(reverse("exchanges:create", args=["sarra"]), {
            "requested_skill": self.photoshop.pk, "offered_skill": self.python.pk, "message": "Salut !",
        })
        return ExchangeRequest.objects.get()

    def test_send_request(self):
        ex = self.send_request()
        self.assertEqual(ex.sender, self.amine)
        self.assertEqual(ex.status, ExchangeRequest.Status.PENDING)

    def test_cannot_request_skill_receiver_does_not_teach(self):
        self.login(self.amine)
        response = self.client.post(reverse("exchanges:create", args=["sarra"]), {
            "requested_skill": self.python.pk, "offered_skill": self.python.pk,
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(ExchangeRequest.objects.exists())

    def test_only_receiver_can_accept(self):
        ex = self.send_request()
        self.client.post(reverse("exchanges:accept", args=[ex.pk]))  # still logged in as sender
        ex.refresh_from_db()
        self.assertEqual(ex.status, ExchangeRequest.Status.PENDING)

        self.login(self.sarra)
        self.client.post(reverse("exchanges:accept", args=[ex.pk]), {"response_message": "Avec plaisir"})
        ex.refresh_from_db()
        self.assertEqual(ex.status, ExchangeRequest.Status.ACCEPTED)
        self.assertEqual(ex.response_message, "Avec plaisir")

    def test_decline(self):
        ex = self.send_request()
        self.login(self.sarra)
        self.client.post(reverse("exchanges:decline", args=[ex.pk]))
        ex.refresh_from_db()
        self.assertEqual(ex.status, ExchangeRequest.Status.DECLINED)

    def test_outsider_cannot_view(self):
        ex = self.send_request()
        self.login(self.mallory)
        self.assertEqual(self.client.get(reverse("exchanges:detail", args=[ex.pk])).status_code, 403)

    def test_full_session_flow(self):
        ex = self.send_request()
        self.login(self.sarra)
        self.client.post(reverse("exchanges:accept", args=[ex.pk]))

        # Sarra proposes a session
        when = (timezone.localtime() + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M")
        self.client.post(reverse("learning_sessions:create", args=[ex.pk]), {
            "topic": "Les calques", "scheduled_at": when, "duration_minutes": 60, "mode": "online",
        })
        session = LearningSession.objects.get()
        self.assertEqual(session.status, LearningSession.Status.PROPOSED)

        # The proposer cannot confirm her own session; Amine can
        self.client.post(reverse("learning_sessions:confirm", args=[session.pk]))
        session.refresh_from_db()
        self.assertEqual(session.status, LearningSession.Status.PROPOSED)
        self.login(self.amine)
        self.client.post(reverse("learning_sessions:confirm", args=[session.pk]))
        session.refresh_from_db()
        self.assertEqual(session.status, LearningSession.Status.CONFIRMED)

        # Can't complete before it happens
        self.client.post(reverse("learning_sessions:complete", args=[session.pk]))
        session.refresh_from_db()
        self.assertEqual(session.status, LearningSession.Status.CONFIRMED)

        # Time passes...
        LearningSession.objects.filter(pk=session.pk).update(scheduled_at=timezone.now() - timedelta(hours=2))
        self.client.post(reverse("learning_sessions:complete", args=[session.pk]))
        session.refresh_from_db()
        self.assertEqual(session.status, LearningSession.Status.COMPLETED)

        # Review, only once
        self.client.post(reverse("learning_sessions:review", args=[session.pk]), {"rating": 5, "comment": "Top"})
        self.client.post(reverse("learning_sessions:review", args=[session.pk]), {"rating": 1})
        self.assertEqual(Review.objects.count(), 1)
        review = Review.objects.get()
        self.assertEqual(review.reviewee, self.sarra)
        self.assertEqual(self.sarra.profile.average_rating, 5)

    def test_session_must_be_in_future(self):
        ex = self.send_request()
        self.login(self.sarra)
        self.client.post(reverse("exchanges:accept", args=[ex.pk]))
        past = (timezone.localtime() - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M")
        response = self.client.post(reverse("learning_sessions:create", args=[ex.pk]), {
            "topic": "X", "scheduled_at": past, "duration_minutes": 60, "mode": "online",
        })
        self.assertContains(response, "dans le futur")
        self.assertFalse(LearningSession.objects.exists())

    def test_cannot_schedule_on_pending_exchange(self):
        ex = self.send_request()
        response = self.client.get(reverse("learning_sessions:create", args=[ex.pk]))
        self.assertRedirects(response, ex.get_absolute_url())

    def test_authenticated_pages_render(self):
        ex = self.send_request()
        for url in [reverse("users:dashboard"), reverse("exchanges:list"), reverse("exchanges:list") + "?tab=sent",
                    reverse("exchanges:list") + "?tab=history", reverse("exchanges:detail", args=[ex.pk]),
                    reverse("learning_sessions:list"), reverse("skills:matches"), reverse("skills:my_skills"),
                    reverse("skills:add"), reverse("users:profile_edit")]:
            self.assertEqual(self.client.get(url).status_code, 200, url)
