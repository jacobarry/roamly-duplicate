# terminal/services.py
from __future__ import annotations
from dataclasses import dataclass
from typing import Optional, List

from django.apps import apps
from django.conf import settings
from django.utils import timezone


@dataclass
class UnifiedPost:
    id: int
    type: str                  # "moment" | "tip" | "trip" | "question" | "boost"
    user_id: int
    title: str
    content: str
    photo_url: Optional[str]
    created_at: timezone.datetime
    review_id: Optional[int] = None
    trip_id: Optional[int] = None


def _get_feed_model():
    """
    Resolve the feed model lazily. Defaults to terminal.Post now.
    You can override with TERMINAL_FEED_MODEL="app_label.ModelName".
    """
    label = getattr(settings, "TERMINAL_FEED_MODEL", "terminal.Post")
    app_label, model_name = label.split(".", 1)
    Model = apps.get_model(app_label, model_name)
    if Model is None:
        raise RuntimeError(f"Could not resolve feed model '{label}'. Check INSTALLED_APPS and migrations.")
    return Model


def _safe_url(filefield) -> Optional[str]:
    if not filefield:
        return None
    try:
        return filefield.url
    except Exception:
        return None


def _first_attr(obj, *names, default=None):
    for n in names:
        if hasattr(obj, n):
            return getattr(obj, n)
    return default


def _row_to_unified(row) -> UnifiedPost:
    """
    Map terminal.Post (and compatible models) to UnifiedPost.
    terminal.Post uses:
      - kind (NOTE/TIP/TRIP/QUESTION/RESHARE)
      - text
      - author
      - created_at
      - optional PostMedia images via .media
    """
    # Map kind -> our public "type"
    kind = _first_attr(row, "kind", default="NOTE") or "NOTE"
    kind_map = {
        "NOTE": "moment",
        "TIP": "tip",
        "TRIP": "trip",
        "QUESTION": "question",
        "RESHARE": "boost",
    }
    type_str = kind_map.get(str(kind), "moment")

    # Use first media image if present
    photo_url = None
    try:
        media = list(getattr(row, "media").all()[:1])
        if media:
            photo_url = _safe_url(getattr(media[0], "image", None))
    except Exception:
        photo_url = None

    return UnifiedPost(
        id=row.pk,
        type=type_str,
        user_id=getattr(getattr(row, "author", None), "pk", 0),
        title=_first_attr(row, "title", "headline", default="") or "",
        content=_first_attr(row, "content", "body", "text", default="") or "",
        photo_url=photo_url,
        created_at=_first_attr(row, "created_at", "created", "ts", default=timezone.now()),
        review_id=None,  # terminal.Post doesn't link reviews directly
        trip_id=None,    # terminal.Post doesn't link trips directly
    )


def fetch_feed(limit: int = 50) -> List[UnifiedPost]:
    Model = _get_feed_model()
    qs = (Model.objects
          .select_related("author")
          .prefetch_related("media")
          .order_by("-created_at")[:limit])
    return [_row_to_unified(r) for r in qs]


def fetch_user_feed(user_id: int, limit: int = 50) -> List[UnifiedPost]:
    Model = _get_feed_model()
    qs = (Model.objects
          .select_related("author")
          .prefetch_related("media")
          .filter(author_id=user_id)
          .order_by("-created_at")[:limit])
    return [_row_to_unified(r) for r in qs]