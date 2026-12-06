from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from learning_sessions.models import LearningSession

from .models import Conversation, Message
from .services import are_friends, friends_of, friendship_exchanges


@login_required
def friends(request):
    user = request.user
    friend_list = list(friends_of(user))
    exchanges = friendship_exchanges(user).select_related("offered_skill", "requested_skill")
    conversations = {
        c.other(user).pk: c
        for c in Conversation.objects.for_user(user).filter(kind=Conversation.Kind.DIRECT).with_inbox_data(user)
    }
    upcoming = (
        LearningSession.objects.for_user(user)
        .filter(scheduled_at__gte=timezone.now(),
                status__in=[LearningSession.Status.PROPOSED, LearningSession.Status.CONFIRMED])
        .order_by("scheduled_at")
    )
    for friend in friend_list:
        friend.shared_exchanges = [e for e in exchanges if friend.pk in (e.sender_id, e.receiver_id)]
        friend.active_exchange = next((e for e in friend.shared_exchanges if e.status == "accepted"), None)
        friend.conversation = conversations.get(friend.pk)
        friend.next_session = next(
            (s for s in upcoming if friend.pk in (s.exchange.sender_id, s.exchange.receiver_id)), None
        )
    friend_list.sort(key=lambda f: (f.conversation.updated_at if f.conversation else timezone.now().replace(year=2000)),
                     reverse=True)
    return render(request, "chat/friends.html", {"friends": friend_list})


@login_required
def inbox(request, pk=None):
    user = request.user
    conversations = Conversation.objects.for_user(user).with_inbox_data(user)
    active = None
    if pk is not None:
        active = get_object_or_404(Conversation.objects.select_related("session", "user_a__profile", "user_b__profile"),
                                   pk=pk)
        if not active.is_participant(user):
            raise PermissionDenied
    return render(request, "chat/inbox.html", {
        "conversations": conversations,
        "active": active,
        "other": active.other(user) if active else None,
        "can_write": active.can_write(user) if active else False,
    })


@login_required
def start_direct(request, username):
    other = get_object_or_404(User, username=username)
    if other == request.user:
        return redirect("chat:inbox")
    a, b = sorted([request.user, other], key=lambda u: u.pk)
    existing = Conversation.objects.filter(kind=Conversation.Kind.DIRECT, user_a=a, user_b=b).first()
    if existing:  # history stays readable even if the friendship ended
        return redirect("chat:conversation", pk=existing.pk)
    if not are_friends(request.user, other):
        messages.warning(request, f"Vous pourrez discuter avec {other.username} dès qu'un échange sera accepté.")
        return redirect("users:profile", username=other.username)
    conv, _ = Conversation.get_or_create_direct(request.user, other)
    return redirect("chat:conversation", pk=conv.pk)


def _conversation_for(request, pk):
    conv = get_object_or_404(Conversation.objects.select_related("session__exchange"), pk=pk)
    if not conv.is_participant(request.user):
        raise PermissionDenied
    return conv


@login_required
def message_list(request, pk):
    """JSON polling endpoint: new messages after ?after=<id>, marks them as read."""
    conv = _conversation_for(request, pk)
    try:
        after = int(request.GET.get("after", 0))
    except ValueError:
        after = 0
    new_messages = list(conv.messages.filter(id__gt=after).select_related("sender__profile")[:200])
    conv.messages.filter(read_at__isnull=True, is_system=False).exclude(sender=request.user).update(
        read_at=timezone.now()
    )
    last_read = (
        conv.messages.filter(sender=request.user, read_at__isnull=False).order_by("-id").values_list("id", flat=True).first()
    )
    return JsonResponse({
        "messages": [m.as_json(request.user) for m in new_messages],
        "read_up_to": last_read or 0,
        "can_write": conv.can_write(request.user),
    })


@login_required
@require_POST
def send_message(request, pk):
    conv = _conversation_for(request, pk)
    if not conv.can_write(request.user):
        return JsonResponse({"error": conv.write_blocked_reason(request.user)}, status=403)
    body = (request.POST.get("body") or "").strip()
    if not body:
        return JsonResponse({"error": "Message vide."}, status=400)
    msg = Message.objects.create(conversation=conv, sender=request.user, body=body[:2000])
    Conversation.objects.filter(pk=conv.pk).update(updated_at=timezone.now())
    return JsonResponse({"message": msg.as_json(request.user)}, status=201)
