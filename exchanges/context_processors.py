from learning_sessions.models import LearningSession

from .models import ExchangeRequest


def pending_counts(request):
    """Badge counters shown in the navbar."""
    if not request.user.is_authenticated:
        return {}
    return {
        "pending_exchange_count": ExchangeRequest.objects.filter(
            receiver=request.user, status=ExchangeRequest.Status.PENDING
        ).count(),
        "pending_session_count": LearningSession.objects.awaiting_confirmation_by(request.user).count(),
    }
