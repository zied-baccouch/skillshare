"""
Friendship is derived from exchanges: two users are friends as soon as an
exchange between them has been accepted (and it stays so once completed).
"""
from django.contrib.auth import get_user_model
from django.db.models import Q

from exchanges.models import ExchangeRequest

FRIEND_STATUSES = [ExchangeRequest.Status.ACCEPTED, ExchangeRequest.Status.COMPLETED]


def friendship_exchanges(user):
    return ExchangeRequest.objects.filter(Q(sender=user) | Q(receiver=user), status__in=FRIEND_STATUSES)


def friend_ids(user):
    ids = set()
    for sender_id, receiver_id in friendship_exchanges(user).values_list("sender_id", "receiver_id"):
        ids.add(receiver_id if sender_id == user.pk else sender_id)
    return ids


def friends_of(user):
    return get_user_model().objects.filter(pk__in=friend_ids(user)).select_related("profile")


def are_friends(user1, user2):
    if user1.pk == user2.pk:
        return False
    return ExchangeRequest.objects.filter(
        Q(sender=user1, receiver=user2) | Q(sender=user2, receiver=user1), status__in=FRIEND_STATUSES
    ).exists()
