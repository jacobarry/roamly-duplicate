# trailblazers/signals.py
from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

from reviews.models import Review
from .models import TrailblazerProfile

# Make the threshold configurable, default to 100.
REQUIRED_APPROVED_REVIEWS = getattr(settings, "TRAILBLAZER_APPROVED_THRESHOLD", 100)


@receiver(post_save, sender=Review)
def ensure_trailblazer_unlock(sender, instance: Review, **kwargs):
    """
    When a user's approved review count reaches the threshold, unlock Trailblazer.
    Fires on every Review save, but we short-circuit unless status is 'approved'.
    """
    user = getattr(instance, "user", None)
    if not user or not getattr(user, "id", None):
        return

    # Only care about approved reviews; if this review isn't approved, skip.
    if getattr(instance, "status", None) != "approved":
        return

    approved_count = Review.objects.filter(user=user, status="approved").count()
    if approved_count < REQUIRED_APPROVED_REVIEWS:
        return

    tb, _ = TrailblazerProfile.objects.get_or_create(owner=user)
    if not tb.unlocked_at:
        tb.unlocked_at = timezone.now()
        tb.save(update_fields=["unlocked_at"])