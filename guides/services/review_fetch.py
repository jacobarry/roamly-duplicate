# guides/services/review_fetch.py
from __future__ import annotations

from datetime import timedelta
from typing import Iterable

from django.db.models import Q
from django.utils import timezone

from reviews.models import Review

# Prefer Postgres full-text search when available; fall back to icontains.
try:
    from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
    HAS_PG_SEARCH = True
except Exception:  # pragma: no cover
    HAS_PG_SEARCH = False


# ------------------------------ helpers ------------------------------

def _approved(qs):
    """
    Filter to visible reviews.
    Your Review model uses a 'status' field with ('pending','approved','rejected').
    If that field isn't present, return qs unchanged.
    """
    if hasattr(Review, "status"):
        return qs.filter(status="approved")
    return qs


def _recent(qs, days: int):
    if days and days > 0:
        since = timezone.now() - timedelta(days=days)
        field = "created_at" if hasattr(Review, "created_at") else "updated_at"
        return qs.filter(**{f"{field}__gte": since})
    return qs


def _location_or_text_q(name: str) -> Q:
    """
    Match destination/place text in multiple fields.
    Your schema: place_name, city_state_country, content.
    """
    clauses = []
    if hasattr(Review, "place_name"):
        clauses.append(Q(place_name__icontains=name))
    if hasattr(Review, "city_state_country"):
        clauses.append(Q(city_state_country__icontains=name))
    # prefer 'content'; fall back to 'body' if present in some installs
    if hasattr(Review, "content"):
        clauses.append(Q(content__icontains=name))
    elif hasattr(Review, "body"):
        clauses.append(Q(body__icontains=name))

    return Q() if not clauses else clauses.pop(0) | sum(clauses[1:], Q())


def _base_queryset(name: str, days: int):
    qs = Review.objects.all()
    qs = _approved(qs)
    qs = _recent(qs, days)
    qs = qs.filter(_location_or_text_q(name))
    return qs


# ------------------------------ public API ------------------------------

def top_reviews_for_destination(name: str, days: int = 365, limit: int = 50):
    """
    Most relevant reviews for a destination string.
    If Postgres FTS is available, use weighted ranking; else order by recency.
    """
    qs = _base_queryset(name, days)

    if HAS_PG_SEARCH:
        vectors = []
        # weight location higher
        if hasattr(Review, "place_name"):
            vectors.append(SearchVector("place_name", weight="A"))
        if hasattr(Review, "city_state_country"):
            vectors.append(SearchVector("city_state_country", weight="A"))
        if hasattr(Review, "content"):
            vectors.append(SearchVector("content", weight="B"))
        elif hasattr(Review, "body"):
            vectors.append(SearchVector("body", weight="B"))

        if vectors:
            vector = vectors[0]
            for v in vectors[1:]:
                vector = vector + v
            query = SearchQuery(name, search_type="plain")
            qs = qs.annotate(rank=SearchRank(vector, query)).order_by("-rank", "-created_at")
        else:
            qs = qs.order_by("-created_at")
    else:
        qs = qs.order_by("-created_at")

    return qs[:limit]


def recent_reviews_for_destination(name: str, days: int = 90, limit: int = 50):
    """Simple most-recent slice; handy for timelines."""
    return _base_queryset(name, days).order_by("-created_at")[:limit]


def reviews_corpus_for_ai(name: str, days: int = 365, limit: int = 200) -> Iterable[str]:
    """
    Yield normalized text for prompts (title optional → mainly content).
    """
    qs = top_reviews_for_destination(name, days=days, limit=limit)
    title_field = "title" if hasattr(Review, "title") else None
    text_field = "content" if hasattr(Review, "content") else ("body" if hasattr(Review, "body") else None)

    for r in qs:
        title = getattr(r, title_field, "") if title_field else ""
        body = getattr(r, text_field, "") if text_field else ""
        text = f"{title}\n\n{body}".strip() if title else (body or "")
        if text:
            yield text