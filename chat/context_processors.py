from django.db.models import Q

from .models import Message


def unread_messages(request):
    if not request.user.is_authenticated:
        return {}
    user = request.user
    count = (
        Message.objects.filter(Q(conversation__user_a=user) | Q(conversation__user_b=user),
                               read_at__isnull=True, is_system=False)
        .exclude(sender=user)
        .count()
    )
    return {"unread_message_count": count}
