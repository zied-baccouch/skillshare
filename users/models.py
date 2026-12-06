from django.conf import settings
from django.db import models
from django.db.models import Avg
from django.db.models.signals import post_save
from django.dispatch import receiver


class Profile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile"
    )
    bio = models.TextField("Biographie", blank=True)
    city = models.CharField("Ville", max_length=100, blank=True)
    university = models.CharField("Université / Établissement", max_length=150, blank=True)
    phone = models.CharField("Téléphone", max_length=20, blank=True)
    avatar = models.ImageField("Photo de profil", upload_to="avatars/", blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Profil"
        verbose_name_plural = "Profils"

    def __str__(self):
        return f"Profil de {self.user.username}"

    @property
    def display_name(self):
        return self.user.get_full_name() or self.user.username

    @property
    def initials(self):
        name = self.display_name.split()
        return "".join(part[0] for part in name[:2]).upper()

    @property
    def average_rating(self):
        avg = self.user.reviews_received.aggregate(avg=Avg("rating"))["avg"]
        return round(avg, 1) if avg else None

    @property
    def review_count(self):
        return self.user.reviews_received.count()


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.create(user=instance)
