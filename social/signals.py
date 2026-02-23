# social/signals.py
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.contenttypes.models import ContentType
from django.conf import settings

from social.models import Activity, Notification
from users.models import UserFollow
from reviews.models import Review, ReviewComment
from guides.models import SavedGuide

User = settings.AUTH_USER_MODEL

def _act(actor, verb, target=None, subject=None, extra=None, privacy="public"):
    t_ct = s_ct = None
    t_id = s_id = None
    if target is not None:
        t_ct = ContentType.objects.get_for_model(target.__class__)
        t_id = target.pk
    if subject is not None:
        s_ct = ContentType.objects.get_for_model(subject.__class__)
        s_id = subject.pk
    return Activity.objects.create(
        actor=actor,
        verb=verb,
        target_ct=t_ct, target_id=t_id,
        subject_ct=s_ct, subject_id=s_id,
        extra=extra or {},
        privacy=privacy
    )

def _notify(user, actor, verb, target=None, message=""):
    t_ct = t_id = None
    if target is not None:
        t_ct = ContentType.objects.get_for_model(target.__class__)
        t_id = target.pk
    return Notification.objects.create(
        user=user, actor=actor, verb=verb, target_ct=t_ct, target_id=t_id, message=message
    )


@receiver(post_save, sender=UserFollow)
def on_follow(sender, instance, created, **kwargs):
    if not created:
        return
    follower = instance.follower
    followee = instance.followee
    _act(follower, "followed", target=followee, privacy="public")
    _notify(followee, follower, "followed", target=followee, message=f"{getattr(follower,'email', 'Someone')} followed you")


@receiver(post_save, sender=Review)
def on_review(sender, instance, created, **kwargs):
    if created:
        _act(instance.user, "posted_review", target=instance, privacy="public")


@receiver(post_save, sender=SavedGuide)
def on_saved_guide(sender, instance, created, **kwargs):
    if created:
        _act(instance.user, "saved_guide", target=instance.guide, privacy="public")


@receiver(post_save, sender=ReviewComment)
def on_review_comment(sender, instance, created, **kwargs):
    if not created:
        return
    review = instance.review
    commenter = instance.user
    owner = review.user
    _act(commenter, "commented", target=review, subject=instance, privacy="public")
    if owner != commenter:
        _notify(owner, commenter, "commented", target=review, message="New comment on your review")