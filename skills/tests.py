from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Skill, UserSkill


class SkillTests(TestCase):
    def setUp(self):
        self.amine = User.objects.create_user("amine", password="pass12345!")
        self.sarra = User.objects.create_user("sarra", password="pass12345!")
        self.python = Skill.objects.create(name="Python")
        self.photoshop = Skill.objects.create(name="Photoshop")

    def add(self, user, skill, kind):
        return UserSkill.objects.create(user=user, skill=skill, kind=kind)

    def test_profile_created_with_user(self):
        self.assertIsNotNone(self.amine.profile)

    def test_matching_finds_reciprocal_users(self):
        self.add(self.amine, self.python, UserSkill.Kind.OFFER)
        self.add(self.amine, self.photoshop, UserSkill.Kind.WANT)
        self.add(self.sarra, self.photoshop, UserSkill.Kind.OFFER)
        self.add(self.sarra, self.python, UserSkill.Kind.WANT)
        matches = UserSkill.objects.matches_for(self.amine)
        self.assertEqual([m.username for m in matches], ["sarra"])
        self.assertEqual(matches[0].can_teach_me, [self.photoshop])

    def test_no_match_when_not_reciprocal(self):
        self.add(self.amine, self.python, UserSkill.Kind.OFFER)
        self.add(self.amine, self.photoshop, UserSkill.Kind.WANT)
        self.add(self.sarra, self.photoshop, UserSkill.Kind.OFFER)
        self.assertEqual(UserSkill.objects.matches_for(self.amine), [])

    def test_add_skill_creates_new_skill_case_insensitively(self):
        self.client.login(username="amine", password="pass12345!")
        self.client.post(reverse("skills:add"), {"skill_name": "python", "kind": "offer", "level": "advanced"})
        self.assertEqual(Skill.objects.filter(name__iexact="python").count(), 1)
        self.client.post(reverse("skills:add"), {"skill_name": "Guitare", "kind": "want", "level": "beginner"})
        self.assertTrue(Skill.objects.filter(name="Guitare").exists())
        self.assertEqual(self.amine.user_skills.count(), 2)

    def test_duplicate_user_skill_rejected(self):
        self.client.login(username="amine", password="pass12345!")
        data = {"skill_name": "Python", "kind": "offer", "level": "advanced"}
        self.client.post(reverse("skills:add"), data)
        response = self.client.post(reverse("skills:add"), data)
        self.assertContains(response, "déjà ajouté")
        self.assertEqual(self.amine.user_skills.count(), 1)

    def test_cannot_delete_someone_elses_skill(self):
        entry = self.add(self.sarra, self.python, UserSkill.Kind.OFFER)
        self.client.login(username="amine", password="pass12345!")
        response = self.client.post(reverse("skills:delete", args=[entry.pk]))
        self.assertEqual(response.status_code, 404)

    def test_explore_filters(self):
        self.add(self.sarra, self.photoshop, UserSkill.Kind.OFFER)
        self.add(self.amine, self.python, UserSkill.Kind.OFFER)
        response = self.client.get(reverse("skills:explore"), {"q": "photo"})
        self.assertContains(response, "sarra")
        self.assertNotContains(response, ">amine<")

    def test_public_pages_render(self):
        for url in [reverse("home"), reverse("skills:list"), reverse("skills:explore"),
                    reverse("skills:detail", args=[self.python.pk]), reverse("users:profile", args=["amine"])]:
            self.assertEqual(self.client.get(url).status_code, 200, url)
