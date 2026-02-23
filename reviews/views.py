# reviews/views.py
from __future__ import annotations

import json
from typing import List, Dict, Optional

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Avg, Count, Q
from django.http import JsonResponse, Http404
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_GET

# Postgres FTS (Django ships this; safe to import)
from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector

from .forms import (
    ReviewForm,
    FullTripReviewForm,
    ReviewFormSet,
    ReviewCommentForm,
)
from .models import (
    Category,
    CategoryQuestion,
    FullTripPhoto,
    FullTripReview,
    Review,
    ReviewAnswer,
    ReviewVote,
    ReviewComment,
)
from places.models import Place


# ───────────────────────────────────────────────────────────────────────────────
# Helpers
# ───────────────────────────────────────────────────────────────────────────────

def _login_redirect(request):
    login_url = getattr(settings, "LOGIN_URL", "/accounts/login/")
    return redirect(f"{login_url}?next={request.get_full_path()}")


def _build_map_points(qs) -> List[Dict]:
    points = []
    for r in qs[:500]:
        lat = getattr(r, "latitude", None) or getattr(r, "lat", None)
        lng = getattr(r, "longitude", None) or getattr(r, "lng", None)
        if lat is None or lng is None:
            continue
        # Portable date format (no %-d which breaks on Windows)
        date_str = r.created_at.strftime("%b %d, %Y") if getattr(r, "created_at", None) else ""
        points.append(
            {
                "lat": lat,
                "lng": lng,
                "place": getattr(r, "place_name", "") or getattr(r, "location", ""),
                "category": getattr(getattr(r, "category", None), "name", "") or "",
                "date": date_str,
            }
        )
    return points


def _slug_swap(s: str) -> Optional[str]:
    swaps = {
        "hotel": "hotels", "hotels": "hotel",
        "restaurant": "restaurants", "restaurants": "restaurant",
        "tour": "tours", "tours": "tour",
        "cruise": "cruises", "cruises": "cruise",
    }
    return swaps.get(s)


def _normalize_db_question_row(row: dict) -> dict:
    # DB has only id/question_text/placeholder — treat as text inputs
    return {
        "id": str(row.get("id")),
        "question_text": row.get("question_text") or "",
        "placeholder": row.get("placeholder") or "",
        "type": "text",
        "input_type": "text",
        "help_text": "",
    }


def _normalize_static_question_row(q: dict) -> dict:
    qtype = q.get("type") or q.get("input_type") or "text"
    return {
        "id": str(q.get("id")),
        "question_text": q.get("label") or q.get("question_text") or q.get("text") or "",
        "placeholder": q.get("placeholder", ""),
        "type": qtype,
        "input_type": qtype,
        "help_text": q.get("help_text", ""),
        "min": q.get("min"),
        "max": q.get("max"),
        "choices": q.get("choices"),
        "required": bool(q.get("required", False)),
        "max_length": q.get("max_length"),
    }


# ───────────────────────────────────────────────────────────────────────────────
# Public listing
# ───────────────────────────────────────────────────────────────────────────────

def reviews_home(request):
    qs = Review.objects.all()

    # Filters
    loc = (request.GET.get("location") or "").strip()
    cat = (request.GET.get("category") or "").strip()
    rating_filter = (request.GET.get("rating") or "").strip()
    sort = (request.GET.get("sort") or "newest").strip()

    if loc:
        qs = qs.filter(city_state_country__icontains=loc)

    if cat:
        if cat.isdigit():
            qs = qs.filter(category_id=int(cat))
        else:
            qs = qs.filter(category__slug=cat)

    if rating_filter and rating_filter.isdigit():
        qs = qs.filter(trip_worthiness__gte=int(rating_filter))

    if sort == "upvoted":
        qs = qs.order_by("-upvotes", "-created_at")
    elif sort == "highest":
        qs = qs.order_by("-trip_worthiness", "-upvotes", "-created_at")
    else:
        qs = qs.order_by("-created_at")

    paginator = Paginator(qs, 24)
    page_number = request.GET.get("page") or 1
    page_obj = paginator.get_page(page_number)

    review_points_json = json.dumps(_build_map_points(qs))

    return render(
        request,
        "reviews/home.html",
        {
            "reviews": page_obj,
            "page_obj": page_obj,
            "categories": Category.objects.all(),
            "selected_loc": loc,
            "selected_cat": cat,
            "review_points_json": review_points_json,
        },
    )


# ───────────────────────────────────────────────────────────────────────────────
# Search (Postgres FTS with fallback)
# ───────────────────────────────────────────────────────────────────────────────

@require_GET
def search(request):
    """
    Full-text search across reviews (title/content) with Postgres ranking.
    Falls back to icontains if FTS isn’t available.
    """
    q = (request.GET.get("q") or "").strip()
    results = Review.objects.none()

    if q:
        try:
            vector = (
                SearchVector("title", weight="A", config="english")
                + SearchVector("content", weight="B", config="english")
            )
            query = SearchQuery(q, config="english")
            results = (
                Review.objects
                .annotate(rank=SearchRank(vector, query))
                .filter(rank__gt=0.001)
                .order_by("-rank", "-created_at")[:200]
            )
        except Exception:
            # Safe fallback if Postgres FTS not available
            results = (
                Review.objects
                .filter(Q(title__icontains=q) | Q(content__icontains=q))
                .order_by("-created_at")[:200]
            )

    return render(request, "reviews/search.html", {"q": q, "results": results})


# ───────────────────────────────────────────────────────────────────────────────
# Full-trip review (kept)
# ───────────────────────────────────────────────────────────────────────────────

@login_required
def submit_full_review(request):
    PAIRS = [
        ("hotel", "hotels"),
        ("restaurant", "restaurants"),
        ("tour", "tours"),
        ("cruise", "cruises"),
    ]
    existing_slugs = set(Category.objects.values_list("slug", flat=True))

    ordered_cats = []
    for singular, plural in PAIRS:
        if singular in existing_slugs:
            ordered_cats.append(Category.objects.get(slug=singular))
        elif plural in existing_slugs:
            ordered_cats.append(Category.objects.get(slug=plural))
    if not ordered_cats:
        ordered_cats = list(Category.objects.all().order_by("name")[:4])

    if request.method == "POST":
        form = FullTripReviewForm(request.POST, request.FILES)
        formset = ReviewFormSet(request.POST, prefix="reviews")

        if form.is_valid() and formset.is_valid():
            trip = form.save(commit=False)
            trip.user = request.user
            trip.save()

            for f in form.cleaned_data.get("photos", []) or []:
                photo = FullTripPhoto.objects.create(image=f)
                trip.photos.add(photo)

            for idx, subform in enumerate(formset.save(commit=False)):
                if idx >= len(ordered_cats):
                    break
                subform.full_trip = trip
                subform.user = request.user
                subform.category = ordered_cats[idx]
                subform.save()

                for name, val in subform.cleaned_data.items():
                    if name.startswith("question_") and val:
                        q_id = int(name.split("_", 1)[1])
                        ReviewAnswer.objects.create(
                            review=subform,
                            question_id=q_id,
                            answer_text=val,
                        )

            messages.success(request, "Your full-trip review was submitted.")
            return redirect("reviews:trip_detail", trip.id)

        messages.error(request, "Please correct the errors below.")
    else:
        form = FullTripReviewForm()
        formset = ReviewFormSet(prefix="reviews")

    for idx, subform in enumerate(formset.forms):
        if idx < len(ordered_cats):
            cat_obj = ordered_cats[idx]
            subform.category_name = cat_obj.name
            subform.initial["category"] = cat_obj.pk
            subform.fields["category"].initial = cat_obj.pk
            subform.initial["full_trip"] = None
            subform.fields["full_trip"].initial = None

    return render(
        request,
        "reviews/submit_full_review.html",
        {"form": form, "formset": formset, "allowed_categories": ordered_cats},
    )


@login_required
def trip_detail(request, trip_id):
    trip = get_object_or_404(FullTripReview, id=trip_id, user=request.user)
    categories = Category.objects.filter(
        slug__in=["hotel", "restaurant", "tour", "cruise", "hotels", "restaurants", "tours", "cruises"]
    ).order_by("name")

    categories_with_reviews = []
    for cat in categories:
        qs_quick = trip.quick_reviews.filter(category=cat).order_by("-created_at")
        categories_with_reviews.append((cat, qs_quick))

    return render(
        request,
        "reviews/trip_detail.html",
        {"trip": trip, "categories_with_reviews": categories_with_reviews},
    )


# ───────────────────────────────────────────────────────────────────────────────
# Individual (quick) review
# ───────────────────────────────────────────────────────────────────────────────

@login_required
def submit_review(request, trip_id=None, cat_slug=None):
    """
    Standalone quick-review form, or pre-filled with a trip/category.
    - Fixes category validation (“Select a valid choice”).
    - Keeps photo upload working (single file).
    - Saves dynamic question_* answers posted by JS.
    """
    initial = {}
    if trip_id and cat_slug:
        category = get_object_or_404(Category, slug=cat_slug)
        initial["category"] = category.pk
        initial["full_trip"] = trip_id

    if request.method == "POST":
        # Normalize category to numeric ID before binding the form (safety if a slug is posted)
        post_data = request.POST.copy()
        cat_val = post_data.get("category")
        if cat_val and not cat_val.isdigit():
            cat_obj = Category.objects.filter(slug=cat_val).first()
            if not cat_obj:
                alt = _slug_swap(cat_val)
                if alt:
                    cat_obj = Category.objects.filter(slug=alt).first()
            if cat_obj:
                post_data["category"] = str(cat_obj.pk)

        form = ReviewForm(post_data, request.FILES, initial=initial)
        if form.is_valid():
            review = form.save(commit=False)
            review.user = request.user
            ft_id = form.cleaned_data.get("full_trip")
            if ft_id:
                review.full_trip = FullTripReview.objects.get(pk=ft_id)
            review.save()

            # Persist dynamic answers coming from the JS-rendered inputs
            try:
                from .question_sets import QUESTION_SETS
            except Exception:
                QUESTION_SETS = {}

            for key in post_data:
                if not key.startswith("question_"):
                    continue
                values = post_data.getlist(key)
                if not values:
                    continue
                qkey = key.split("_", 1)[1]
                value_str = ", ".join(v.strip() for v in values if v.strip())
                if not value_str:
                    continue

                try:
                    if str(qkey).isdigit():
                        ReviewAnswer.objects.create(review=review, question_id=int(qkey), answer_text=value_str)
                    else:
                        cat = review.category
                        pool = QUESTION_SETS.get(cat.slug) or QUESTION_SETS.get((cat.slug or "").rstrip("s")) or []
                        label = next((x.get("label") or x.get("question_text") for x in pool if str(x.get("id")) == str(qkey)), qkey)
                        cq, _ = CategoryQuestion.objects.get_or_create(category=cat, question_text=label)
                        ReviewAnswer.objects.create(review=review, question=cq, answer_text=value_str)
                except Exception:
                    # Never block submit if a single answer fails
                    pass

            messages.success(request, "Thanks! Your review was submitted.")
            if ft_id:
                return redirect("reviews:trip_detail", ft_id)
            return redirect("reviews:home")
        else:
            messages.error(request, "Please correct the errors below.")
    else:
        form = ReviewForm(initial=initial)

    return render(request, "reviews/submit_review.html", {"form": form, "trip_id": trip_id})


@login_required
def submit_review_for_trip(request, trip_id, cat_slug):
    category = get_object_or_404(Category, slug=cat_slug)
    initial = {"category": category.pk, "full_trip": trip_id}
    form = ReviewForm(initial=initial)
    return render(request, "reviews/_quick_review_form_fragment.html", {"form": form, "trip_id": trip_id})


# ───────────────────────────────────────────────────────────────────────────────
# Category questions (JSON)
# ───────────────────────────────────────────────────────────────────────────────

@require_GET
def get_category_questions(request, category_id: int):
    qs = CategoryQuestion.objects.filter(category_id=category_id).values("id", "question_text", "placeholder")
    data = [_normalize_db_question_row(row) for row in qs]

    if not data:
        cat = get_object_or_404(Category, id=category_id)
        try:
            from .question_sets import QUESTION_SETS
        except Exception:
            QUESTION_SETS = {}
        fallback = (
            QUESTION_SETS.get(cat.slug)
            or QUESTION_SETS.get((cat.slug or "").rstrip("s"))
            or []
        )
        data = [_normalize_static_question_row(q) for q in fallback]

    return JsonResponse(data, safe=False)


@require_GET
def category_questions(request, slug: str):
    try:
        from .question_sets import QUESTION_SETS
    except Exception:
        QUESTION_SETS = {}

    static_list = (
        QUESTION_SETS.get(slug)
        or QUESTION_SETS.get(slug.rstrip("s"))
        or []
    )
    if static_list:
        return JsonResponse([_normalize_static_question_row(q) for q in static_list], safe=False)

    try:
        cat = Category.objects.get(slug=slug)
    except Category.DoesNotExist:
        alt = _slug_swap(slug)
        if not alt:
            raise Http404("Unknown category")
        cat = get_object_or_404(Category, slug=alt)

    qs = CategoryQuestion.objects.filter(category=cat).values("id", "question_text", "placeholder")
    data = [_normalize_db_question_row(row) for row in qs]
    return JsonResponse(data, safe=False)


# ───────────────────────────────────────────────────────────────────────────────
# Review detail + comments
# ───────────────────────────────────────────────────────────────────────────────

def review_detail(request, review_id):
    review = get_object_or_404(Review, id=review_id)
    comments = review.comments.select_related("user__profile").all()

    if request.method == "POST":
        if not request.user.is_authenticated:
            return _login_redirect(request)
        comment_form = ReviewCommentForm(request.POST)
        if comment_form.is_valid():
            new_comment = comment_form.save(commit=False)
            new_comment.user = request.user
            new_comment.review = review
            new_comment.save()
            return redirect("reviews:detail", review.id)
    else:
        comment_form = ReviewCommentForm()

    related_reviews = Review.objects.filter(
        city_state_country=review.city_state_country
    ).exclude(id=review.id)[:5]
    other_reviews_by_user = Review.objects.filter(
        user=review.user
    ).exclude(id=review.id)[:5]

    return render(
        request,
        "reviews/review_detail.html",
        {
            "review": review,
            "comments": comments,
            "comment_form": comment_form,
            "related_reviews": related_reviews,
            "other_reviews_by_user": other_reviews_by_user,
        },
    )


# ───────────────────────────────────────────────────────────────────────────────
# Voting
# ───────────────────────────────────────────────────────────────────────────────

@login_required
def upvote_review(request, review_id):
    review = get_object_or_404(Review, id=review_id)
    vote, created = ReviewVote.objects.get_or_create(
        user=request.user, review=review, defaults={"is_upvote": True}
    )
    if not created and vote.is_upvote:
        return JsonResponse({"error": "Already upvoted"}, status=400)

    vote.is_upvote = True
    vote.save()

    up_count = ReviewVote.objects.filter(review=review, is_upvote=True).count()
    down_count = ReviewVote.objects.filter(review=review, is_upvote=False).count()
    review.upvotes = up_count
    review.downvotes = down_count
    review.save(update_fields=["upvotes", "downvotes"])

    return JsonResponse({"upvotes": up_count, "downvotes": down_count})


@login_required
def downvote_review(request, review_id):
    review = get_object_or_404(Review, id=review_id)
    vote, created = ReviewVote.objects.get_or_create(
        user=request.user, review=review, defaults={"is_upvote": False}
    )
    if not created and not vote.is_upvote:
        return JsonResponse({"error": "Already downvoted"}, status=400)

    vote.is_upvote = False
    vote.save()

    up_count = ReviewVote.objects.filter(review=review, is_upvote=True).count()
    down_count = ReviewVote.objects.filter(review=review, is_upvote=False).count()
    review.upvotes = up_count
    review.downvotes = down_count
    review.save(update_fields=["upvotes", "downvotes"])

    return JsonResponse({"upvotes": up_count, "downvotes": down_count})


# ───────────────────────────────────────────────────────────────────────────────
# Edit / Delete
# ───────────────────────────────────────────────────────────────────────────────

@login_required
def edit_review(request, review_id):
    review = get_object_or_404(Review, id=review_id, user=request.user)
    form = ReviewForm(request.POST or None, request.FILES or None, instance=review)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Your review has been updated.")
        return redirect("reviews:detail", review.id)
    if request.method == "POST":
        messages.error(request, "Please correct the errors below.")
    return render(request, "reviews/edit_review.html", {"form": form, "review": review})


@login_required
def delete_review(request, review_id):
    review = get_object_or_404(Review, id=review_id, user=request.user)
    if request.method == "POST":
        review.delete()
        messages.success(request, "Review deleted.")
        return redirect("reviews:home")
    return render(request, "reviews/delete_review.html", {"review": review})


# ───────────────────────────────────────────────────────────────────────────────
# Place hub
# ───────────────────────────────────────────────────────────────────────────────

def place_reviews(request):
    """
    Legacy name/city/category hub: /reviews/place/?name=...&city=...&cat=restaurant
    """
    name = (request.GET.get("name") or "").strip()
    city = (request.GET.get("city") or "").strip()
    cat_slug = (request.GET.get("cat") or "").strip()

    category = get_object_or_404(Category, slug=cat_slug)
    qs = Review.objects.filter(
        place_name__iexact=name,
        city_state_country__iexact=city,
        category=category,
    ).order_by("-created_at")

    agg = qs.aggregate(avg=Avg("trip_worthiness"), count=Count("id"))
    context = {
        "place_name": name,
        "city_state_country": city,
        "category": category,
        "reviews": qs,
        "avg_score": agg["avg"] or 0,
        "review_count": agg["count"] or 0,
    }
    return render(request, "reviews/place_hub.html", context)


def place_hub(request, place_id: int):
    """
    Canonical Place hub by internal Place ID.
    """
    place = get_object_or_404(Place, pk=place_id)
    reviews = Review.objects.filter(place=place).order_by("-created_at")
    # If/when you want to surface Terminal posts tied to this place:
    # from terminal.models import FeedItem
    # posts = FeedItem.objects.filter(place=place).order_by("-created_at")

    return render(
        request,
        "reviews/place_hub.html",
        {
            "place": place,
            "reviews": reviews,
            # "posts": posts,
        },
    )