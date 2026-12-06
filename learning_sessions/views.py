from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from chat.models import Conversation
from exchanges.models import ExchangeRequest

from .forms import CancelForm, ReviewForm, SessionForm
from .models import LearningSession

Status = LearningSession.Status


def _get_session(request, pk):
    session = get_object_or_404(
        LearningSession.objects.select_related("exchange__sender__profile", "exchange__receiver__profile",
                                               "exchange__offered_skill", "exchange__requested_skill",
                                               "proposed_by"),
        pk=pk,
    )
    if not session.is_participant(request.user):
        raise PermissionDenied
    return session


@login_required
def session_list(request):
    sessions = LearningSession.objects.for_user(request.user)
    now = timezone.now()
    return render(request, "learning_sessions/session_list.html", {
        "upcoming": sessions.filter(scheduled_at__gte=now, status__in=[Status.PROPOSED, Status.CONFIRMED]),
        "to_complete": sessions.filter(scheduled_at__lt=now, status=Status.CONFIRMED),
        # Finished, cancelled, or proposals that expired without confirmation
        "past": sessions.filter(
            Q(status__in=[Status.COMPLETED, Status.CANCELLED]) | Q(scheduled_at__lt=now, status=Status.PROPOSED)
        ).order_by("-scheduled_at"),
    })


@login_required
def session_create(request, exchange_pk):
    exchange = get_object_or_404(ExchangeRequest, pk=exchange_pk)
    if not exchange.is_participant(request.user):
        raise PermissionDenied
    if exchange.status != ExchangeRequest.Status.ACCEPTED:
        messages.error(request, "Une séance ne peut être planifiée que pour un échange accepté.")
        return redirect(exchange)
    initial = {"topic": f"{exchange.requested_skill} ⇄ {exchange.offered_skill}"}
    form = SessionForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        session = form.save(commit=False)
        session.exchange = exchange
        session.proposed_by = request.user
        session.save()
        messages.success(request, "Séance proposée ! L'autre participant doit maintenant la confirmer.")
        return redirect(session)
    return render(request, "learning_sessions/session_form.html", {"form": form, "exchange": exchange})


@login_required
def session_detail(request, pk):
    session = _get_session(request, pk)
    user = request.user
    conversation = Conversation.get_or_create_for_session(session)[0] if session.chat_open else None
    return render(request, "learning_sessions/session_detail.html", {
        "session": session,
        "conversation": conversation,
        "other": session.exchange.other_party(user),
        "can_confirm": session.can_confirm(user),
        "can_cancel": session.can_cancel(user),
        "can_complete": session.can_complete(user),
        "can_review": session.can_review(user),
        "can_edit": session.status == Status.PROPOSED and session.proposed_by == user and not session.is_past,
        "reviews": session.reviews.select_related("reviewer", "reviewee"),
        "cancel_form": CancelForm(),
        "review_form": ReviewForm(),
    })


@login_required
def session_update(request, pk):
    session = _get_session(request, pk)
    if session.proposed_by != request.user or session.status != Status.PROPOSED:
        messages.error(request, "Seule une séance que vous avez proposée et non confirmée peut être modifiée.")
        return redirect(session)
    form = SessionForm(request.POST or None, instance=session)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Séance mise à jour.")
        return redirect(session)
    return render(request, "learning_sessions/session_form.html", {"form": form, "exchange": session.exchange,
                                                                    "session": session})


@login_required
@require_POST
def session_confirm(request, pk):
    session = _get_session(request, pk)
    if session.can_confirm(request.user):
        session.status = Status.CONFIRMED
        session.save(update_fields=["status", "updated_at"])
        messages.success(request, "Séance confirmée !")
    else:
        messages.error(request, "Vous ne pouvez pas confirmer cette séance.")
    return redirect(session)


@login_required
@require_POST
def session_cancel(request, pk):
    session = _get_session(request, pk)
    form = CancelForm(request.POST)
    if session.can_cancel(request.user) and form.is_valid():
        session.status = Status.CANCELLED
        session.cancel_reason = form.cleaned_data["reason"]
        session.save(update_fields=["status", "cancel_reason", "updated_at"])
        messages.info(request, "Séance annulée.")
    else:
        messages.error(request, "Cette séance ne peut pas être annulée.")
    return redirect(session)


@login_required
@require_POST
def session_complete(request, pk):
    session = _get_session(request, pk)
    if session.can_complete(request.user):
        session.status = Status.COMPLETED
        session.save(update_fields=["status", "updated_at"])
        messages.success(request, "Séance terminée. Prenez un instant pour l'évaluer !")
    else:
        messages.error(request, "Seule une séance confirmée et passée peut être marquée comme terminée.")
    return redirect(session)


@login_required
@require_POST
def session_review(request, pk):
    session = _get_session(request, pk)
    if not session.can_review(request.user):
        messages.error(request, "Vous ne pouvez pas évaluer cette séance.")
        return redirect(session)
    form = ReviewForm(request.POST)
    if form.is_valid():
        review = form.save(commit=False)
        review.session = session
        review.reviewer = request.user
        review.reviewee = session.exchange.other_party(request.user)
        review.save()
        messages.success(request, "Merci pour votre évaluation !")
    else:
        messages.error(request, "Évaluation invalide : choisissez une note entre 1 et 5.")
    return redirect(session)
