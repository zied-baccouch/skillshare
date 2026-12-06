from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import SkillSearchForm, UserSkillForm
from .models import Category, Skill, UserSkill


def skill_list(request):
    """Catalogue of all skills, searchable and filterable by category."""
    skills = Skill.objects.with_counts().select_related("category").order_by("name")
    q = request.GET.get("q", "").strip()
    category_slug = request.GET.get("category", "")
    if q:
        skills = skills.filter(Q(name__icontains=q) | Q(description__icontains=q))
    if category_slug:
        skills = skills.filter(category__slug=category_slug)
    page = Paginator(skills, 24).get_page(request.GET.get("page"))
    return render(request, "skills/skill_list.html", {
        "page_obj": page, "categories": Category.objects.all(), "q": q, "current_category": category_slug,
    })


def skill_detail(request, pk):
    skill = get_object_or_404(Skill.objects.select_related("category"), pk=pk)
    entries = skill.user_skills.select_related("user__profile")
    return render(request, "skills/skill_detail.html", {
        "skill": skill,
        "teachers": entries.filter(kind=UserSkill.Kind.OFFER),
        "learners": entries.filter(kind=UserSkill.Kind.WANT),
    })


def explore(request):
    """Find people by their skills."""
    form = SkillSearchForm(request.GET or None)
    entries = UserSkill.objects.select_related("user__profile", "skill__category")
    if request.user.is_authenticated:
        entries = entries.exclude(user=request.user)
    if form.is_valid():
        data = form.cleaned_data
        if data["q"]:
            q = data["q"]
            entries = entries.filter(
                Q(skill__name__icontains=q) | Q(description__icontains=q)
                | Q(user__username__icontains=q) | Q(user__first_name__icontains=q) | Q(user__last_name__icontains=q)
            )
        if data["category"]:
            entries = entries.filter(skill__category=data["category"])
        if data["kind"]:
            entries = entries.filter(kind=data["kind"])
        if data["level"]:
            entries = entries.filter(level=data["level"])
        if data["city"]:
            entries = entries.filter(user__profile__city__icontains=data["city"])
    page = Paginator(entries, 18).get_page(request.GET.get("page"))
    querystring = request.GET.copy()
    querystring.pop("page", None)
    return render(request, "skills/explore.html", {
        "form": form, "page_obj": page, "querystring": querystring.urlencode(),
    })


@login_required
def matches(request):
    return render(request, "skills/matches.html", {"matches": UserSkill.objects.matches_for(request.user)})


@login_required
def my_skills(request):
    entries = request.user.user_skills.select_related("skill__category")
    return render(request, "skills/my_skills.html", {
        "offered": entries.filter(kind=UserSkill.Kind.OFFER),
        "wanted": entries.filter(kind=UserSkill.Kind.WANT),
    })


@login_required
def userskill_create(request):
    initial = {"kind": request.GET.get("kind", UserSkill.Kind.OFFER), "skill_name": request.GET.get("name", "")}
    form = UserSkillForm(request.POST or None, user=request.user, initial=initial)
    if request.method == "POST" and form.is_valid():
        entry = form.save()
        messages.success(request, f"« {entry.skill} » a été ajoutée à vos compétences.")
        return redirect("skills:my_skills")
    return render(request, "skills/userskill_form.html", {"form": form, "all_skills": Skill.objects.all()})


@login_required
def userskill_update(request, pk):
    entry = get_object_or_404(UserSkill, pk=pk, user=request.user)
    form = UserSkillForm(request.POST or None, user=request.user, instance=entry)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Compétence mise à jour.")
        return redirect("skills:my_skills")
    return render(request, "skills/userskill_form.html", {"form": form, "entry": entry, "all_skills": Skill.objects.all()})


@login_required
@require_POST
def userskill_delete(request, pk):
    entry = get_object_or_404(UserSkill, pk=pk, user=request.user)
    name = entry.skill.name
    entry.delete()
    messages.info(request, f"« {name} » a été retirée de vos compétences.")
    return redirect("skills:my_skills")
