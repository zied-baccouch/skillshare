from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from chat.models import Conversation, Message
from skills.models import UserSkill

from .forms import ExchangeRequestForm, ResponseForm
from .models import ExchangeRequest

Status = ExchangeRequest.Status


@login_required
def exchange_list(request):
    tab = request.GET.get("tab", "received")
    status = request.GET.get("status", "")
    base = ExchangeRequest.objects.select_related(
        "sender__profile", "receiver__profile", "offered_skill", "requested_skill"
    )
    if tab == "sent":
        exchanges = base.filter(sender=request.user)
    elif tab == "history":
        exchanges = base.for_user(request.user).exclude(status=Status.PENDING)
    else:
        tab = "received"
        exchanges = base.filter(receiver=request.user)
    if status:
        exchanges = exchanges.filter(status=status)
    return render(request, "exchanges/exchange_list.html", {
        "exchanges": exchanges, "tab": tab, "status": status, "statuses": Status.choices,
    })


@login_required
def exchange_create(request, username):
    receiver = get_object_or_404(User, username=username)
    if receiver == request.user:
        messages.warning(request, "Vous ne pouvez pas vous envoyer une demande à vous-même.")
        return redirect("users:dashboard")

    if not request.user.user_skills.filter(kind=UserSkill.Kind.OFFER).exists():
        messages.warning(request, "Ajoutez d'abord au moins une compétence que vous pouvez enseigner.")
        return redirect(f"{reverse('skills:add')}?kind=offer")
    if not receiver.user_skills.filter(kind=UserSkill.Kind.OFFER).exists():
        messages.warning(request, f"{receiver.username} n'a encore aucune compétence à enseigner.")
        return redirect("users:profile", username=receiver.username)

    initial = {}
    if request.GET.get("skill"):
        initial["requested_skill"] = request.GET["skill"]
    form = ExchangeRequestForm(request.POST or None, sender=request.user, receiver=receiver, initial=initial)
    if request.method == "POST" and form.is_valid():
        exchange = form.save()
        messages.success(request, f"Votre demande a été envoyée à {receiver.username}.")
        return redirect(exchange)
    return render(request, "exchanges/exchange_form.html", {"form": form, "receiver": receiver})


@login_required
def exchange_detail(request, pk):
    exchange = get_object_or_404(
        ExchangeRequest.objects.select_related("sender__profile", "receiver__profile",
                                               "offered_skill", "requested_skill"), pk=pk
    )
    if not exchange.is_participant(request.user):
        raise PermissionDenied
    return render(request, "exchanges/exchange_detail.html", {
        "exchange": exchange,
        "other": exchange.other_party(request.user),
        "sessions": exchange.sessions.select_related("proposed_by").order_by("scheduled_at"),
        "response_form": ResponseForm(),
    })


def _get_exchange_or_403(request, pk):
    exchange = get_object_or_404(ExchangeRequest, pk=pk)
    if not exchange.is_participant(request.user):
        raise PermissionDenied
    return exchange


@login_required
@require_POST
def exchange_respond(request, pk, action):
    """Receiver accepts or declines a pending request."""
    exchange = _get_exchange_or_403(request, pk)
    if exchange.receiver != request.user or exchange.status != Status.PENDING:
        messages.error(request, "Cette demande ne peut plus être traitée.")
        return redirect(exchange)
    form = ResponseForm(request.POST)
    response = form.cleaned_data["response_message"] if form.is_valid() else ""
    if action == "accept":
        exchange.set_status(Status.ACCEPTED, response)
        conv, _ = Conversation.get_or_create_direct(exchange.sender, exchange.receiver)
        Message.system(conv, f"🎉 {exchange.receiver.profile.display_name} a accepté l'échange "
                             f"{exchange.requested_skill} ⇄ {exchange.offered_skill}. Vous êtes maintenant amis !")
        messages.success(request, f"Demande acceptée ! {exchange.sender.username} fait maintenant partie de vos amis.")
    else:
        exchange.set_status(Status.DECLINED, response)
        messages.info(request, "Demande refusée.")
    return redirect(exchange)


@login_required
@require_POST
def exchange_cancel(request, pk):
    exchange = _get_exchange_or_403(request, pk)
    if exchange.status in (Status.PENDING, Status.ACCEPTED):
        exchange.set_status(Status.CANCELLED)
        messages.info(request, "L'échange a été annulé.")
    return redirect(exchange)


@login_required
@require_POST
def exchange_complete(request, pk):
    exchange = _get_exchange_or_403(request, pk)
    if exchange.status == Status.ACCEPTED:
        exchange.set_status(Status.COMPLETED)
        messages.success(request, "Échange marqué comme terminé. Merci pour votre partage !")
    return redirect(exchange)
