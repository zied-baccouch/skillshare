from datetime import timedelta

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from exchanges.models import ExchangeRequest
from learning_sessions.models import LearningSession, Review
from skills.models import Category, Skill, UserSkill

CATEGORIES = {
    "Programmation": ("bi-code-slash", ["Python", "JavaScript", "Django", "SQL", "Java", "C++"]),
    "Design": ("bi-palette", ["Photoshop", "Figma", "Illustrator", "UI/UX Design"]),
    "Langues": ("bi-translate", ["Anglais", "Espagnol", "Allemand", "Arabe littéraire"]),
    "Musique": ("bi-music-note-beamed", ["Guitare", "Piano", "Solfège"]),
    "Mathématiques": ("bi-calculator", ["Algèbre linéaire", "Statistiques", "Analyse"]),
    "Bureautique": ("bi-file-earmark-spreadsheet", ["Excel", "PowerPoint"]),
    "Multimédia": ("bi-camera-reels", ["Montage vidéo", "Photographie"]),
}

DEMO_USERS = [
    # username, first, last, city, university, offers, wants
    ("amine", "Amine", "Ben Ali", "Tunis", "INSAT", [("Python", "advanced"), ("Django", "intermediate")],
     [("Photoshop", "beginner"), ("Guitare", "beginner")]),
    ("sarra", "Sarra", "Trabelsi", "Tunis", "ESSTED", [("Photoshop", "expert"), ("Figma", "advanced")],
     [("Python", "beginner"), ("Anglais", "intermediate")]),
    ("youssef", "Youssef", "Gharbi", "Sousse", "ISITCom", [("Guitare", "advanced"), ("Anglais", "expert")],
     [("Django", "beginner"), ("Excel", "intermediate")]),
    ("lina", "Lina", "Haddad", "Sfax", "FSEG Sfax", [("Excel", "expert"), ("Statistiques", "advanced")],
     [("Figma", "beginner"), ("Python", "beginner")]),
    ("mehdi", "Mehdi", "Jlassi", "Tunis", "ENIT", [("JavaScript", "advanced"), ("SQL", "advanced")],
     [("Piano", "beginner"), ("Montage vidéo", "intermediate")]),
]


CHAT_SCRIPT = [
    ("sarra", "Salut Amine ! Merci pour la séance Python, c'était super clair 🙏"),
    ("amine", "Avec plaisir ! Tu as réussi l'exercice sur les boucles ?"),
    ("sarra", "Oui ! Par contre les dictionnaires, c'est encore flou 😅"),
    ("amine", "On les revoit à la prochaine séance, promis. Et toi, tu me montres les calques ?"),
    ("sarra", "Carrément, prépare une photo à retoucher 📸"),
]


class Command(BaseCommand):
    help = "Crée les catégories, les compétences et (optionnellement) des utilisateurs de démonstration."

    def add_arguments(self, parser):
        parser.add_argument("--no-users", action="store_true", help="Ne créer que les catégories et compétences.")

    def _seed_chat(self, users):
        from chat.models import Conversation, Message

        amine, sarra = users["amine"], users["sarra"]
        conv, created = Conversation.get_or_create_direct(amine, sarra)
        if created:
            Message.system(conv, "🎉 Sarra Trabelsi a accepté l'échange Photoshop ⇄ Python. Vous êtes maintenant amis !")
            for username, body in CHAT_SCRIPT:
                Message.objects.create(conversation=conv, sender=users[username], body=body,
                                       read_at=timezone.now() if username == "amine" else None)

        # A confirmed session that started 20 minutes ago → its chat is open
        exchange = ExchangeRequest.objects.filter(sender=amine, receiver=sarra).first()
        if exchange and not LearningSession.objects.filter(exchange=exchange, topic="Les dictionnaires Python").exists():
            live = LearningSession.objects.create(
                exchange=exchange, proposed_by=amine, topic="Les dictionnaires Python",
                scheduled_at=timezone.now() - timedelta(minutes=20), duration_minutes=90,
                status=LearningSession.Status.CONFIRMED, mode=LearningSession.Mode.ONLINE,
                location="https://meet.google.com/demo-live",
            )
            live_conv, _ = Conversation.get_or_create_for_session(live)
            Message.objects.create(conversation=live_conv, sender=sarra, body="Je suis connectée sur Meet, tu me vois ? 🎥")
        self.stdout.write(self.style.SUCCESS("Discussions de démo créées (amine et sarra, dont une séance en cours)."))

    def handle(self, *args, **options):
        for cat_name, (icon, skills) in CATEGORIES.items():
            category, _ = Category.objects.get_or_create(name=cat_name, defaults={"icon": icon})
            for skill_name in skills:
                Skill.objects.get_or_create(name=skill_name, defaults={"category": category})
        self.stdout.write(self.style.SUCCESS(f"{Category.objects.count()} catégories, {Skill.objects.count()} compétences."))

        if options["no_users"]:
            return

        users = {}
        for username, first, last, city, uni, offers, wants in DEMO_USERS:
            user, created = User.objects.get_or_create(
                username=username, defaults={"first_name": first, "last_name": last, "email": f"{username}@example.com"}
            )
            if created:
                user.set_password("demo12345")
                user.save()
                user.profile.city = city
                user.profile.university = uni
                user.profile.bio = f"Étudiant(e) à {uni}, passionné(e) par le partage de connaissances."
                user.profile.save()
            for kind, entries in ((UserSkill.Kind.OFFER, offers), (UserSkill.Kind.WANT, wants)):
                for skill_name, level in entries:
                    UserSkill.objects.get_or_create(
                        user=user, skill=Skill.objects.get(name=skill_name), kind=kind, defaults={"level": level}
                    )
            users[username] = user

        # A finished exchange with a reviewed session, and a pending request
        if not ExchangeRequest.objects.filter(sender=users["amine"], receiver=users["sarra"]).exists():
            ex = ExchangeRequest.objects.create(
                sender=users["amine"], receiver=users["sarra"],
                offered_skill=Skill.objects.get(name="Python"), requested_skill=Skill.objects.get(name="Photoshop"),
                message="Salut Sarra ! Je peux t'aider en Python si tu m'apprends les bases de Photoshop.",
                status=ExchangeRequest.Status.ACCEPTED, responded_at=timezone.now(),
            )
            past = LearningSession.objects.create(
                exchange=ex, proposed_by=users["amine"], topic="Introduction à Python",
                scheduled_at=timezone.now() - timedelta(days=3), status=LearningSession.Status.COMPLETED,
                mode=LearningSession.Mode.ONLINE, location="https://meet.google.com/demo",
            )
            Review.objects.create(session=past, reviewer=users["sarra"], reviewee=users["amine"], rating=5,
                                  comment="Très pédagogue, merci !")
            Review.objects.create(session=past, reviewer=users["amine"], reviewee=users["sarra"], rating=4,
                                  comment="Super séance, à refaire.")
            LearningSession.objects.create(
                exchange=ex, proposed_by=users["sarra"], topic="Les calques dans Photoshop",
                scheduled_at=timezone.now() + timedelta(days=2, hours=3), mode=LearningSession.Mode.IN_PERSON,
                location="Bibliothèque universitaire, salle 2",
            )
            ExchangeRequest.objects.create(
                sender=users["youssef"], receiver=users["amine"],
                offered_skill=Skill.objects.get(name="Guitare"), requested_skill=Skill.objects.get(name="Django"),
                message="Je t'apprends la guitare contre quelques cours de Django ?",
            )
        self._seed_chat(users)
        self.stdout.write(self.style.SUCCESS(
            "Utilisateurs de démo : amine, sarra, youssef, lina, mehdi (mot de passe : demo12345)"
        ))
