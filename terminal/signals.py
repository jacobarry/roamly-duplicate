# terminal/signals.py
from __future__ import annotations

import logging
from datetime import datetime
from typing import Optional

from django.db import transaction
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from django.utils import timezone

from .models import FeedItem

log = logging.getLogger(__name__)

# Which feed item kinds should create/link Reviews?
SYNCABLE_TYPES = {"moment", "trip"}        # you can add "tip" later if desired

# How many “insight” rows to keep on profile
INSIGHTS_MAX = 100
INSIGHTS_PREFIX = "feed-"


# ───────────────────────────────────────────────────────────────────────────────
# Insights mirror (tips/questions)
# ───────────────────────────────────────────────────────────────────────────────

def _append_insight(profile, *, item_id: int, type_: str, title: str, content: str, created_at):
    """Insert/refresh a lightweight row in profile.profile_widgets_data['insights']."""
    store = profile.profile_widgets_data or {}
    arr = store.get("insights", [])
    if not isinstance(arr, list):
        arr = []

    row = {
        "id": f"{INSIGHTS_PREFIX}{item_id}",
        "type": (type_ or "moment"),
        "title": (title or "")[:200],
        "content": (content or "")[:600],
        "created_at": (created_at or timezone.now()).isoformat(),
    }

    arr = [r for r in arr if r.get("id") != row["id"]]
    arr.insert(0, row)
    store["insights"] = arr[:INSIGHTS_MAX]
    profile.profile_widgets_data = store
    profile.save(update_fields=["profile_widgets_data"])


# ───────────────────────────────────────────────────────────────────────────────
# Review mapping helpers (match your Review schema)
# ───────────────────────────────────────────────────────────────────────────────

def _get_default_category():
    """
    Return a safe default Category (slug 'misc').
    Create it if it doesn't exist.
    """
    from reviews.models import Category
    cat, _ = Category.objects.get_or_create(slug="misc", defaults={"name": "Misc"})
    return cat

def _guess_category_for_item(item: FeedItem):
    """
    Optional smarter routing based on item.type. Extend as you like.
    """
    from reviews.models import Category
    slug = None
    t = (item.type or "").lower()
    if t == "moment":
        slug = "attractions"  # or "restaurants"/"hotels" depending on your design
    elif t == "trip":
        slug = "tours"
    if slug:
        cat = Category.objects.filter(slug=slug).first()
        if cat:
            return cat
    return _get_default_category()

def _safe_str(x: Optional[str], fallback: str = "") -> str:
    return (x or "").strip() or fallback

def _map_feeditem_to_review_kwargs(item: FeedItem) -> dict:
    """
    Map a FeedItem into fields of reviews.models.Review (your real schema).
    Required fields: user, category, place_name, city_state_country, content.
    """
    from reviews.models import FullTripReview  # for type hints only

    # Try to use location/destination sensibly
    place = _safe_str(getattr(item, "location_name", None))
    city  = _safe_str(getattr(item, "location_city", None))
    if not city:
        city = "Unknown"

    # If this feed item references a FullTripReview, prefer that destination
    full_trip = getattr(item, "trip", None)
    if getattr(item, "type", "") == "trip" and full_trip:
        place = place or _safe_str(getattr(full_trip, "destination", None), "Trip")

    category = _guess_category_for_item(item)

    data = {
        "user": item.user,
        "category": category,
        "place_name": place or "Untitled",
        "city_state_country": city,
        "content": _safe_str(getattr(item, "content", None)),
        "status": "pending",                   # matches your STATUS_CHOICES
        # optional: seed trip_worthiness based on reactions, etc.
        # "trip_worthiness": 3,
    }

    # Link the trip object if present and model allows it
    if getattr(item, "type", "") == "trip" and full_trip:
        data["full_trip"] = full_trip

    # If your FeedItem carries a single image field compatible with Review.photo
    if hasattr(item, "hero_image") and getattr(item, "hero_image"):
        data["photo"] = item.hero_image

    return data


# ───────────────────────────────────────────────────────────────────────────────
# Signal receivers
# ───────────────────────────────────────────────────────────────────────────────

@receiver(post_save, sender=FeedItem)
def on_feeditem_save(sender, instance: FeedItem, created: bool, **kwargs):
    """
    - On create:
        * tips/questions → append to profile insights
        * moments/trips  → create a Review if missing, then link it
    - On update:
        * if a Review is linked, lightly mirror title/content-ish changes
    """
    def after_commit():
        # Mirror insights for Tips/Questions
        try:
            t = (instance.type or "").lower()
            if t in {"tip", "question"}:
                prof = getattr(instance.user, "profile", None)
                if prof:
                    _append_insight(
                        prof,
                        item_id=instance.pk,
                        type_=t,
                        title=_safe_str(getattr(instance, "title", None)),
                        content=_safe_str(getattr(instance, "content", None)),
                        created_at=getattr(instance, "created_at", timezone.now()),
                    )
        except Exception as e:
            log.warning("Insights mirror failed for FeedItem %s: %s", instance.pk, e)

        # Create/link Review for syncable types
        if (instance.type or "").lower() in SYNCABLE_TYPES:
            try:
                if not instance.review_id:
                    from reviews.models import Review
                    rv = Review.objects.create(**_map_feeditem_to_review_kwargs(instance))
                    # Update the FK without triggering another post_save mapping pass
                    sender.objects.filter(pk=instance.pk).update(review_id=rv.id)
                else:
                    # Lightly mirror edits to the linked Review (non-destructive)
                    rv = instance.review
                    changed = False
                    new_content = _safe_str(getattr(instance, "content", None))
                    if new_content and getattr(rv, "content", "") != new_content:
                        rv.content = new_content
                        changed = True

                    # If location_name was added later, we can backfill place_name once if it was Untitled
                    new_place = _safe_str(getattr(instance, "location_name", None))
                    if new_place and rv.place_name in {"Untitled", ""}:
                        rv.place_name = new_place
                        changed = True

                    if changed:
                        rv.save(update_fields=["content", "place_name"])
            except Exception as e:
                log.warning("FeedItem→Review sync failed for FeedItem %s: %s", instance.pk, e)

    transaction.on_commit(after_commit)


@receiver(post_delete, sender=FeedItem)
def on_feeditem_delete(sender, instance: FeedItem, **kwargs):
    """
    Do NOT delete reviews automatically; they’re durable content and feed search/AI.
    If you prefer cascade, uncomment below.
    """
    # try:
    #     if instance.review_id:
    #         instance.review.delete()
    # except Exception:
    #     pass
    return