from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from chat.services import are_friends, friend_ids
from exchanges.models import ExchangeRequest
from learning_sessions.models import LearningSession
from skills.models import Skill, UserSkill

from .forms import ProfileForm, SignUpForm, UserUpdateForm


def home(request):
    if request.user.is_authenticated:
        return redirect("users:dashboard")
    context = {
        "user_count": User.objects.count(),
        "skill_count": Skill.objects.count(),
        "exchange_count": ExchangeRequest.objects.filter(status=ExchangeRequest.Status.ACCEPTED).count(),
        "popular_skills": Skill.objects.popular()[:8],
    }
    return render(request, "home.html", context)


def signup(request):
    if request.user.is_authenticated:
        return redirect("users:dashboard")
    form = SignUpForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "Bienvenue sur SkillShare ! Complétez votre profil et ajoutez vos compétences.")
        return redirect("users:profile_edit")
    return render(request, "users/signup.html", {"form": form})


@login_required
def dashboard(request):
    user = request.user
    offered = UserSkill.objects.filter(user=user, kind=UserSkill.Kind.OFFER).select_related("skill")
    wanted = UserSkill.objects.filter(user=user, kind=UserSkill.Kind.WANT).select_related("skill")
    ids = friend_ids(user)
    context = {
        "friends": User.objects.filter(pk__in=ids).select_related("profile")[:8],
        "stats": {
            "friends": len(ids),
            "active_exchanges": ExchangeRequest.objects.for_user(user).filter(
                status=ExchangeRequest.Status.ACCEPTED).count(),
            "sessions_done": LearningSession.objects.for_user(user).filter(
                status=LearningSession.Status.COMPLETED).count(),
            "skills": offered.count() + wanted.count(),
        },
        "offered": offered,
        "wanted": wanted,
        "matches": UserSkill.objects.matches_for(user)[:6],
        "incoming": ExchangeRequest.objects.filter(
            receiver=user, status=ExchangeRequest.Status.PENDING
        ).select_related("sender", "offered_skill", "requested_skill")[:5],
        "upcoming_sessions": LearningSession.objects.for_user(user)
        .filter(
            scheduled_at__gte=timezone.now(),
            status__in=[LearningSession.Status.PROPOSED, LearningSession.Status.CONFIRMED],
        )
        .order_by("scheduled_at")[:5],
    }
    return render(request, "users/dashboard.html", context)


def profile_detail(request, username):
    profile_user = get_object_or_404(User.objects.select_related("profile"), username=username)
    context = {
        "profile_user": profile_user,
        "is_friend": request.user.is_authenticated and are_friends(request.user, profile_user),
        "offered": profile_user.user_skills.filter(kind=UserSkill.Kind.OFFER).select_related("skill__category"),
        "wanted": profile_user.user_skills.filter(kind=UserSkill.Kind.WANT).select_related("skill__category"),
        "reviews": profile_user.reviews_received.select_related("reviewer")[:10],
        "completed_count": ExchangeRequest.objects.filter(
            Q(sender=profile_user) | Q(receiver=profile_user),
            status=ExchangeRequest.Status.COMPLETED,
        ).count(),
    }
    return render(request, "users/profile_detail.html", context)


@login_required
def profile_edit(request):
    user_form = UserUpdateForm(request.POST or None, instance=request.user)
    profile_form = ProfileForm(request.POST or None, request.FILES or None, instance=request.user.profile)
    if request.method == "POST" and user_form.is_valid() and profile_form.is_valid():
        user_form.save()
        profile_form.save()
        messages.success(request, "Votre profil a été mis à jour.")
        return redirect("users:profile", username=request.user.username)
    return render(request, "users/profile_edit.html", {"user_form": user_form, "profile_form": profile_form})
