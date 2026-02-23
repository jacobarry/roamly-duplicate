# reviews/signals.py
from django.conf import settings
from django.db.models.signals import pre_save, post_save
from django.dispatch import receiver

from .models import Review
from users.models import Profile


def _reviews_per_credit() -> int:
    """How many approved reviews earn 1 guide credit."""
    return int(getattr(settings, "GUIDE_REVIEWS_PER_CREDIT", 5) or 5)


def _is_approved(obj: Review) -> bool:
    """
    Determine whether a Review is 'approved' across different schema variants.
    Order of precedence:
      1) is_approved (bool)
      2) approved (bool)
      3) status == 'approved' (str/choice)
      4) no approval field → treat as approved (auto-approved flow)
    """
    if hasattr(obj, "is_approved"):
        return bool(getattr(obj, "is_approved"))
    if hasattr(obj, "approved"):
        return bool(getattr(obj, "approved"))
    if hasattr(obj, "status"):
        try:
            return str(getattr(obj, "status") or "").lower() == "approved"
        except Exception:
            return False
    # No approval concept → count on creation
    return True


def _add_progress_for(user):
    """Increment progress; award credits when threshold reached."""
    if not user or not getattr(user, "is_authenticated", False):
        return
    profile, _ = Profile.objects.get_or_create(user=user)

    N = _reviews_per_credit()
    progress = (profile.reviews_toward_next_credit or 0) + 1
    gained = progress // N
    profile.reviews_toward_next_credit = progress % N
    if gained:
        profile.guide_credits = (profile.guide_credits or 0) + gained
        profile.save(update_fields=["guide_credits", "reviews_toward_next_credit"])
    else:
        profile.save(update_fields=["reviews_toward_next_credit"])


@receiver(pre_save, sender=Review)
def _capture_prior_approval(sender, instance: Review, **kwargs):
    """
    Capture the prior 'approved' state so we can detect False→True on update.
    (On create, instance.pk is None, so we skip.)
    """
    if not instance.pk:
        instance._was_approved = False
        return

    try:
        prev = sender.objects.get(pk=instance.pk)
    except sender.DoesNotExist:
        instance._was_approved = False
        return

    instance._was_approved = _is_approved(prev)


@receiver(post_save, sender=Review)
def _maybe_award_credit(sender, instance: Review, created: bool, **kwargs):
    """
    - On create: if approved (or no approval concept), add progress.
    - On update: if approval flipped False→True, add progress.
    """
    now_approved = _is_approved(instance)

    if created:
        if now_approved:
            _add_progress_for(instance.user)
        return

    # Update path: detect False → True
    was_approved = getattr(instance, "_was_approved", False)
    if not was_approved and now_approved:
        _add_progress_for(instance.user)