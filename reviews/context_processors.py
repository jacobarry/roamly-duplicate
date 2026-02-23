# reviews/context_processors.py
from typing import Dict

def unread_notification_count(request) -> Dict[str, int]:
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return {"unread_notification_count": 0}
    try:
        from reviews.models import ReviewComment
        return {
            "unread_notification_count": ReviewComment.objects.filter(
                review__user=user, is_read=False
            ).count()
        }
    except Exception:
        return {"unread_notification_count": 0}