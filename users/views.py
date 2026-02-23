# users/views.py

import json
from dateutil.relativedelta import relativedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.db import IntegrityError, transaction
from django.db.models import Avg, Count, Sum
from django.http import HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.utils.safestring import mark_safe
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods, require_POST

from .forms import MessagingPrefsForm
from .models import Profile, UserFollow
from guides.models import SavedGuide
from planner.models import Trip
from reviews.models import Review, ReviewComment
from terminal.services import fetch_user_feed  # <-- feed import

# Stripe is optional during development; keep placeholder only
try:
    import stripe  # type: ignore
    stripe.api_key = getattr(settings, "STRIPE_SECRET_KEY", "")
except Exception:
    stripe = None  # noqa: F401


# ---------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------

def _safe_file_url(filefield):
    if not filefield:
        return None
    name = getattr(filefield, "name", "")
    if not name:
        return None
    try:
        return filefield.url
    except Exception:
        return None


def _first_file_url(profile, *field_names):
    for fname in field_names:
        if hasattr(profile, fname):
            url = _safe_file_url(getattr(profile, fname))
            if url:
                return url
    return None


def _normalize_layout_items(raw):
    LEGACY_KEY_MAP = {
        "countriesVisited": "countries",
        "savedGuides": "saved-guides",
        "upcomingTrips": "trips",
        "bio": "bio",
        "reviews": "reviews",
    }
    norm = []
    for it in raw or []:
        i = it.get("i") or it.get("key") or it.get("id")
        if not i:
            continue
        wtype = it.get("type") or LEGACY_KEY_MAP.get(i, i)
        norm.append({
            "i": str(i),
            "type": str(wtype),
            "x": int(it.get("x", 0)),
            "y": int(it.get("y", 0)),
            "w": int(it.get("w", 4)),
            "h": int(it.get("h", 4)),
            **{k: v for k, v in it.items() if k not in {"key", "id", "i", "type", "x", "y", "w", "h"}},
        })
    return norm


DEFAULT_PROFILE_LAYOUT = [
    {"i": "hero",    "type": "hero",            "x": 0, "y": 0,  "w": 12, "h": 10},
    {"i": "stats",   "type": "stats",           "x": 0, "y": 10, "w": 12, "h": 4},
    {"i": "reviews", "type": "review-carousel", "x": 0, "y": 14, "w": 12, "h": 8},
    {"i": "trips",   "type": "upcoming-trips",  "x": 0, "y": 22, "w": 6,  "h": 10},
    {"i": "guides",  "type": "saved-guides",    "x": 6, "y": 22, "w": 6,  "h": 10},
]


# ---------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------

class CustomLoginView(LoginView):
    template_name = "users/sign_in.html"

    def get_success_url(self):
        if self.request.user.is_staff:
            return reverse_lazy("admin:index")
        return reverse_lazy("users:user_dashboard")


class CustomLogoutView(LogoutView):
    http_method_names = ["get", "post", "options"]
    next_page = reverse_lazy("home:home")  # ensure this named URL exists

    def get(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


def sign_up(request):
    """
    Function-based sign-up view (used by URLs).
    """
    from .forms import CustomUserCreationForm
    form = CustomUserCreationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                user = form.save()
        except IntegrityError as e:
            msg = str(e)
            if "users_profile_user_id" in msg or "profile_user_id_key" in msg:
                email = form.cleaned_data.get("email")
                User = get_user_model()
                try:
                    user = User.objects.get(email=email)
                except User.DoesNotExist:
                    form.add_error(None, "We hit an unexpected error creating your account. Please try again.")
                    return render(request, "users/sign_up.html", {"form": form})
            else:
                form.add_error("email", "This email is already registered.")
                return render(request, "users/sign_up.html", {"form": form})

        raw_password = form.cleaned_data.get("password1")
        authed = authenticate(request, email=user.email, password=raw_password)
        if authed is not None:
            login(request, authed)
            return redirect("users:complete_profile")

        messages.success(request, "Your account was created. Please sign in to continue.")
        return redirect("users:login")

    return render(request, "users/sign_up.html", {"form": form})


# ---------------------------------------------------------------------
# Profile completion & editing
# ---------------------------------------------------------------------

@login_required
def complete_profile(request):
    from .forms import ProfileForm
    profile, _ = Profile.objects.get_or_create(user=request.user)
    form = ProfileForm(request.POST or None, request.FILES or None, instance=profile)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("users:user_dashboard")
    return render(
        request,
        "users/profile_form.html",
        {"form": form, "profile": profile, "mode": "create"},
    )


@login_required
def edit_profile_view(request):
    from .forms import ProfileForm as _ProfileForm
    profile = request.user.profile
    form = _ProfileForm(request.POST or None, request.FILES or None, instance=profile)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("users:user_dashboard")
    return render(
        request,
        "users/profile_form.html",
        {"form": form, "profile": profile, "mode": "edit"},
    )


@login_required
def edit_billing(request):
    profile = request.user.profile
    if request.method == "POST":
        sub = request.POST.get("subscription_type", profile.subscription_type)
        if sub not in ("free", "ad_free"):
            messages.error(request, "Invalid subscription selection.")
        else:
            profile.subscription_type = sub
            billing_cycle = request.POST.get("billing_cycle")
            if hasattr(profile, "billing_cycle") and billing_cycle:
                profile.billing_cycle = billing_cycle
            profile.save()
            messages.success(request, "Your subscription settings have been updated.")
        return redirect("users:user_dashboard")
    return render(request, "users/edit_billing.html", {"profile": profile})


@login_required
def edit_account(request):
    user = request.user
    if request.method == "POST":
        user.email = request.POST.get("email", user.email)
        user.save()
        return redirect("users:user_dashboard")
    return render(request, "users/edit_account.html", {"user": user})


# ---------------------------------------------------------------------
# Dashboards (private)
# ---------------------------------------------------------------------

@login_required
def dashboard_view(request):
    profile = request.user.profile
    reviews = Review.objects.filter(user=request.user).order_by("-created_at")

    total_reviews = reviews.count()
    approved_reviews = reviews.filter(status="approved").count()
    approval_rate = round((approved_reviews / total_reviews) * 100, 1) if total_reviews else 0
    total_upvotes = reviews.aggregate(total=Sum("upvotes"))["total"] or 0

    now = timezone.now()
    month_labels, month_counts = [], []
    for i in range(5, -1, -1):
        dt = now - relativedelta(months=i)
        start = dt.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        end = start + relativedelta(months=1)
        month_labels.append(dt.strftime("%b"))
        month_counts.append(reviews.filter(created_at__gte=start, created_at__lt=end).count())

    saved_guides = SavedGuide.objects.filter(user=request.user).count()
    saved_guides_list = (
        SavedGuide.objects.filter(user=request.user)
        .select_related("guide")
        .order_by("-saved_at")
    )

    trips = Trip.objects.filter(user=request.user).order_by("start_date")
    saved_plans = trips.count()

    milestones = [100, 250, 500, 1000]
    next_milestone = next((m for m in milestones if m > total_reviews), milestones[-1])
    progress_pct = int((total_reviews / next_milestone) * 100) if next_milestone else 0

    followee_ids = request.user.following.values_list("followee_id", flat=True)
    recent_followee_reviews = (
        Review.objects.filter(user_id__in=followee_ids, status="approved")
        .order_by("-created_at")[:3]
    )

    free_guides_per_month = getattr(settings, "FREE_GUIDES_PER_MONTH", 1)
    guide_reviews_per_credit = getattr(settings, "GUIDE_REVIEWS_PER_CREDIT", 5)

    # NEW: recent posts pulled from terminal feed
    try:
        recent_posts = fetch_user_feed(request.user.id, limit=10)
    except Exception:
        recent_posts = []

    return render(request, "users/dashboard.html", {
        "profile": profile,
        "reviews": reviews,
        "total_reviews": total_reviews,
        "approved_reviews": approved_reviews,
        "approval_rate": approval_rate,
        "total_upvotes": int(total_upvotes),
        "month_labels": json.dumps(month_labels),
        "month_counts": json.dumps(month_counts),
        "saved_guides": saved_guides,
        "saved_guides_list": saved_guides_list,
        "travel_plans": trips,
        "saved_plans": saved_plans,
        "next_milestone": next_milestone,
        "progress_pct": progress_pct,
        "badges": profile.badges,
        "recent_followee_reviews": recent_followee_reviews,
        "free_guides_per_month": free_guides_per_month,
        "guide_reviews_per_credit": guide_reviews_per_credit,
        # Feed:
        "recent_posts": recent_posts,
    })


@login_required
def review_dashboard(request):
    reviews = Review.objects.filter(user=request.user).order_by("-created_at")
    total = reviews.count()
    approved = reviews.filter(status="approved").count()
    avg_rating = round(reviews.aggregate(avg=Avg("trip_worthiness"))["avg"] or 0, 1)
    approval_rate = round((approved / total) * 100, 1) if total else 0
    up = reviews.aggregate(total=Sum("upvotes"))["total"] or 0
    down = reviews.aggregate(total=Sum("downvotes"))["total"] or 0

    return render(request, "users/dashboard_reviews.html", {
        "reviews": reviews,
        "total_reviews": total,
        "avg_rating": avg_rating,
        "approval_rate": approval_rate,
        "total_upvotes": int(up),
        "total_downvotes": int(down),
        "review_earnings": 0.00,
    })


@login_required
def travel_guide_dashboard(request):
    saved_guides = (
        SavedGuide.objects.filter(user=request.user)
        .select_related("guide")
        .order_by("-saved_at")
    )
    return render(request, "users/dashboard_guides.html", {"saved_guides": saved_guides})


@login_required
def travel_planner_dashboard(request):
    trips = Trip.objects.filter(user=request.user).order_by("-start_date")
    return render(request, "users/dashboard_planner.html", {"travel_plans": trips})


# ---------------------------------------------------------------------
# Notifications
# ---------------------------------------------------------------------

@login_required
def notifications_view(request):
    comments = ReviewComment.objects.filter(review__user=request.user).order_by("-created_at")
    return render(request, "users/notifications.html", {"comments": comments})


# ---------------------------------------------------------------------
# Public profile (React = default) + legacy template
# ---------------------------------------------------------------------

def _build_profile_bootstrap(profile):
    """
    Single bootstrap payload for both the editor host and the public viewer host.
    Includes small public-safe previews so the public page can render real content
    without calling owner-only APIs.
    """
    user = profile.user

    avatar_url = _first_file_url(profile, "avatar", "profile_picture", "photo", "image")
    cover_url  = _first_file_url(profile, "cover_photo", "cover", "header_image", "banner_image")

    # Aggregated stats (public-safe)
    reviews_qs = Review.objects.filter(user=user, status="approved")
    stats = {
        "review_count": reviews_qs.count(),
        "avg_worthiness": round(float(reviews_qs.aggregate(avg=Avg("trip_worthiness"))["avg"] or 0), 1),
        "followers": UserFollow.objects.filter(followee=user).count(),
        "following": UserFollow.objects.filter(follower=user).count(),
    }

    # Public-safe widget previews
    recent_reviews = [
        {
            "id": r.id,
            "place_name": r.place_name,
            "rating": r.trip_worthiness,
            "created_at": r.created_at.isoformat() if hasattr(r.created_at, "isoformat") else "",
        }
        for r in reviews_qs.order_by("-created_at")[:10]
    ]

    today = timezone.localdate()
    upcoming_trips_qs = Trip.objects.filter(user=user, start_date__gte=today).order_by("start_date")[:6]
    upcoming_trips = [
        {
            "id": t.id,
            "destination": t.destination,
            "start_date": t.start_date.isoformat() if t.start_date else None,
            "end_date": t.end_date.isoformat() if t.end_date else None,
            "imageUrl": _safe_file_url(getattr(t, "cover_photo", None)),
        }
        for t in upcoming_trips_qs
    ]

    saved_guides_qs = (
        SavedGuide.objects.filter(user=user)
        .select_related("guide")
        .order_by("-saved_at")[:8]
    )
    saved_guides = []
    for sg in saved_guides_qs:
        g = sg.guide
        img = getattr(g, "image", None) or getattr(g, "photo", None) or getattr(g, "hero_image", None)
        saved_guides.append({
            "id": getattr(g, "id", None),
            "title": str(g),
            "saved_at": sg.saved_at.strftime("%-m/%-d/%Y") if hasattr(sg.saved_at, "strftime") else "",
            "imageUrl": _safe_file_url(img),
        })

    layout = profile.profile_layout or DEFAULT_PROFILE_LAYOUT

    return {
        "profile": {
            "first_name": profile.first_name,
            "last_name": profile.last_name,
            "display_name": profile.display_name,
            "tagline": profile.tagline,
            "hometown": profile.hometown,
            "bio": profile.bio,
            "favorite_location": profile.favorite_location,
            "bucket_list_trip": profile.bucket_list_trip,
            "countries": profile.countries_manual or [],
            "badges": profile.badges,
            "public_slug": profile.public_slug,
            "avatarUrl": avatar_url,
            "coverPhotoUrl": cover_url,
            "coverPositionX": getattr(profile, "cover_position_x", 50),
            "coverPositionY": getattr(profile, "cover_position_y", 50),
        },
        "layout": _normalize_layout_items(layout),
        "widgets_data": profile.profile_widgets_data or {},
        "public_data": {
            "recent_reviews": recent_reviews,
            "upcoming_trips": upcoming_trips,
            "saved_guides": saved_guides,
        },
        "stats": stats,
    }


def public_profile_react(request, slug):
    """
    Public viewer: React-based profile page that hydrates from bootstrap_json.
    """
    profile = get_object_or_404(Profile, public_slug=slug)

    # Ensure the user has a layout (don’t overwrite existing)
    if not profile.profile_layout:
        profile.profile_layout = DEFAULT_PROFILE_LAYOUT
        profile.save(update_fields=["profile_layout"])

    bootstrap = _build_profile_bootstrap(profile)

    # NEW: add public-safe recent posts from terminal feed
    try:
        owner = profile.user
        public_posts = fetch_user_feed(owner.id, limit=10)
    except Exception:
        public_posts = []

    def _serialize_post(p):
        # p may be a dict or an object; handle both
        if isinstance(p, dict):
            created_at = p.get("created_at")
            iso = created_at.isoformat() if hasattr(created_at, "isoformat") else created_at
            return {
                "id": p.get("id"),
                "type": p.get("type"),
                "title": p.get("title"),
                "content": (p.get("content") or "")[:200],
                "photoUrl": p.get("photo_url") or p.get("photoUrl"),
                "created_at": iso,
            }
        created_at = getattr(p, "created_at", None)
        iso = created_at.isoformat() if hasattr(created_at, "isoformat") else created_at
        return {
            "id": getattr(p, "id", None),
            "type": getattr(p, "type", None),
            "title": getattr(p, "title", None),
            "content": (getattr(p, "content", "") or "")[:200],
            "photoUrl": getattr(p, "photo_url", None),
            "created_at": iso,
        }

    bootstrap["public_data"]["recent_posts"] = [_serialize_post(p) for p in (public_posts or [])]

    display_name = (
        profile.display_name
        or " ".join([profile.first_name or "", profile.last_name or ""]).strip()
        or getattr(profile.user, "username", None)
        or (profile.user.email.split("@")[0] if getattr(profile.user, "email", None) else "Traveler")
    )

    is_following = (
        request.user.is_authenticated
        and request.user != profile.user
        and UserFollow.objects.filter(follower=request.user, followee=profile.user).exists()
    )

    return render(
        request,
        "users/public_profile_react.html",
        {
            "bootstrap_json": mark_safe(json.dumps(bootstrap)),
            "slug": slug,
            "profile": profile,
            "display_name": display_name,
            "avatar_url": _first_file_url(profile, "avatar", "profile_picture", "photo", "image"),
            "cover_url": _first_file_url(profile, "cover_photo", "cover", "header_image", "banner_image"),
            "is_following": is_following,
        },
    )


def public_profile_legacy(request, slug):
    """
    Old server-rendered profile (kept at /legacy/ for reference).
    """
    profile = get_object_or_404(Profile, public_slug=slug)
    user = profile.user

    reviews_qs = Review.objects.filter(user=user, status="approved").order_by("-created_at")
    stats = reviews_qs.aggregate(
        review_count=Count("id"),
        avg_worthiness=Avg("trip_worthiness"),
    )
    stats["avg_worthiness"] = round(stats["avg_worthiness"] or 0, 1)

    saved_guides = (
        SavedGuide.objects.filter(user=user)
        .select_related("guide")
        .order_by("-saved_at")
    )
    trips = Trip.objects.filter(user=user).order_by("start_date")

    is_following = (
        request.user.is_authenticated
        and request.user != user
        and UserFollow.objects.filter(follower=request.user, followee=user).exists()
    )

    followers_count = UserFollow.objects.filter(followee=user).count()
    following_count = UserFollow.objects.filter(follower=user).count()

    return render(request, "users/public_profile.html", {
        "profile": profile,
        "reviews": reviews_qs,
        "stats": stats,
        "saved_guides": saved_guides,
        "saved_plans": trips,
        "is_following": is_following,
        "followers_count": followers_count,
        "following_count": following_count,
    })


@login_required
def follow_user_view(request, slug):
    profile = get_object_or_404(Profile, public_slug=slug)
    if request.user != profile.user:
        UserFollow.objects.get_or_create(follower=request.user, followee=profile.user)
        messages.success(request, f"You are now following {profile.user.email}.")
    else:
        messages.error(request, "You can't follow yourself.")
    return redirect("users:public_profile", slug=slug)


@login_required
def unfollow_user_view(request, slug):
    profile = get_object_or_404(Profile, public_slug=slug)
    UserFollow.objects.filter(follower=request.user, followee=profile.user).delete()
    messages.success(request, f"You have unfollowed {profile.user.email}.")
    return redirect("users:public_profile", slug=slug)


# ---------------------------------------------------------------------
# Dashboard & profile layout APIs
# ---------------------------------------------------------------------

@login_required
@require_http_methods(["GET", "POST"])
def dashboard_layout(request):
    profile = request.user.profile
    if request.method == "GET":
        return JsonResponse(profile.dashboard_layout or [], safe=False)

    try:
        layout = json.loads(request.body)
        if not isinstance(layout, list):
            raise ValueError
    except (json.JSONDecodeError, ValueError):
        return HttpResponseBadRequest("Invalid layout payload")
    profile.dashboard_layout = layout
    profile.save(update_fields=["dashboard_layout"])
    return JsonResponse(profile.dashboard_layout, safe=False)


@login_required
@require_http_methods(["POST"])
def update_dashboard_layout(request):
    return dashboard_layout(request)


@login_required
@require_http_methods(["GET", "POST"])
def profile_layout(request):
    profile = request.user.profile

    if request.method == "GET":
        raw = profile.profile_layout
        if not raw:
            raw = DEFAULT_PROFILE_LAYOUT
            profile.profile_layout = raw
            profile.save(update_fields=["profile_layout"])
        return JsonResponse(_normalize_layout_items(raw), safe=False)

    try:
        layout = json.loads(request.body)
        if not isinstance(layout, list):
            raise ValueError
    except (json.JSONDecodeError, ValueError):
        return HttpResponseBadRequest("Invalid layout payload")

    norm = _normalize_layout_items(layout)
    profile.profile_layout = norm
    profile.save(update_fields=["profile_layout"])
    return JsonResponse(norm, safe=False)


@login_required
@require_http_methods(["POST"])
def update_profile_layout(request):
    return profile_layout(request)


# ---------------------------------------------------------------------
# React widget JSON feeds (owner)
# ---------------------------------------------------------------------

@login_required
def profile_data(request):
    profile = request.user.profile
    avatar_url = _first_file_url(profile, "avatar", "profile_picture", "photo", "image")
    cover_url  = _first_file_url(profile, "cover_photo", "cover", "header_image", "banner_image")

    return JsonResponse({
        "first_name": profile.first_name,
        "last_name": profile.last_name,
        "display_name": profile.display_name,
        "tagline": profile.tagline,
        "hometown": profile.hometown,
        "bio": profile.bio,
        "favorite_location": profile.favorite_location,
        "bucket_list_trip": profile.bucket_list_trip,
        "countries": profile.countries_manual or [],
        "avatarUrl": avatar_url,
        "coverPhotoUrl": cover_url,
        "coverPositionX": getattr(profile, "cover_position_x", 50),
        "coverPositionY": getattr(profile, "cover_position_y", 50),
        "badges": profile.badges,
        "public_slug": profile.public_slug,
    })


@login_required
def profile_reviews(request):
    qs = Review.objects.filter(user=request.user, status="approved").order_by("-created_at")[:5]
    return JsonResponse([
        {
            "id": r.id,
            "place_name": r.place_name,
            "rating": r.trip_worthiness,
            "created_at": r.created_at.isoformat(),
        } for r in qs
    ], safe=False)


@login_required
def profile_trips(request):
    profile = request.user.profile
    selected_ids = set(profile.trips_manual or [])
    today = timezone.localdate()

    qs = Trip.objects.filter(user=request.user, start_date__gte=today).order_by("start_date")[:20]

    items = [{
        "id": t.id,
        "destination": t.destination,
        "start_date": t.start_date.isoformat() if t.start_date else None,
        "end_date": t.end_date.isoformat() if t.end_date else None,
        "budget": t.budget,
        "imageUrl": _safe_file_url(getattr(t, "cover_photo", None)),
    } for t in qs]

    if request.GET.get("legacy") == "1":
        if selected_ids:
            items = [t for t in items if t["id"] in selected_ids]
        return JsonResponse(items, safe=False)

    if request.GET.get("all") != "1" and selected_ids:
        filtered = [t for t in items if t["id"] in selected_ids]
    else:
        filtered = items
    return JsonResponse({"items": filtered, "selected": list(selected_ids)})


@login_required
def profile_saved_guides(request):
    profile = request.user.profile
    selected_ids = set(profile.saved_guides_manual or [])

    saved_qs = (
        SavedGuide.objects.filter(user=request.user)
        .select_related("guide")
        .order_by("-saved_at")[:30]
    )

    items = []
    for sg in saved_qs:
        g = sg.guide
        img = getattr(g, "image", None) or getattr(g, "photo", None) or getattr(g, "hero_image", None)
        items.append({
            "id": g.id,
            "title": str(g),
            "saved_at": sg.saved_at.strftime("%-m/%-d/%Y") if hasattr(sg.saved_at, "strftime") else "",
            "imageUrl": _safe_file_url(img),
        })

    if request.GET.get("legacy") == "1":
        if selected_ids:
            items = [x for x in items if x["id"] in selected_ids]
        return JsonResponse(items, safe=False)

    return JsonResponse({"items": items, "selected": list(selected_ids)})


@login_required
def profile_countries(request):
    profile = request.user.profile
    manual = profile.countries_manual or []
    today = timezone.localdate()
    from planner.models import Trip as PlannerTrip
    trip_countries = set(
        PlannerTrip.objects.filter(user=request.user, start_date__gte=today)
        .values_list("destination", flat=True)
    )
    return JsonResponse(sorted(set(manual) | set(trip_countries)), safe=False)


@login_required
@require_POST
def profile_countries_update(request):
    try:
        data = json.loads(request.body)
        manual = data.get("countries", [])
        if not isinstance(manual, list):
            raise ValueError
    except (json.JSONDecodeError, ValueError):
        return HttpResponseBadRequest("Invalid payload")
    profile = request.user.profile
    profile.countries_manual = manual
    profile.save(update_fields=["countries_manual"])
    return JsonResponse({"countries": profile.countries_manual})


# ---------------------------------------------------------------------
# Cover-photo & position
# ---------------------------------------------------------------------

@login_required
@require_http_methods(["POST"])
def upload_cover_photo(request):
    file_obj = request.FILES.get("cover") or request.FILES.get("cover_photo")
    if not file_obj:
        return HttpResponseBadRequest("No cover file provided")
    profile = request.user.profile
    if hasattr(profile, "cover_photo"):
        profile.cover_photo = file_obj
        profile.save(update_fields=["cover_photo"])
        return JsonResponse({"coverUrl": _safe_file_url(profile.cover_photo)})
    if hasattr(profile, "cover"):
        profile.cover = file_obj
        profile.save(update_fields=["cover"])
        return JsonResponse({"coverUrl": _safe_file_url(profile.cover)})
    profile.cover_photo = file_obj
    profile.save()
    return JsonResponse({"coverUrl": _safe_file_url(getattr(profile, "cover_photo", None))})


@login_required
@require_http_methods(["POST"])
def update_cover_position(request):
    try:
        payload = json.loads(request.body)
    except json.JSONDecodeError:
        return HttpResponseBadRequest("Invalid JSON")

    def _clamp(v, lo=0, hi=100):
        try:
            return max(lo, min(hi, int(v)))
        except Exception:
            return 50

    profile = request.user.profile
    profile.cover_position_x = _clamp(payload.get("x", getattr(profile, "cover_position_x", 50)))
    profile.cover_position_y = _clamp(payload.get("y", getattr(profile, "cover_position_y", 50)))
    profile.save(update_fields=["cover_position_x", "cover_position_y"])
    return JsonResponse({
        "coverPositionX": profile.cover_position_x,
        "coverPositionY": profile.cover_position_y,
    })


# ---------------------------------------------------------------------
# Manual-widgets update endpoints
# ---------------------------------------------------------------------

@login_required
@require_POST
def update_saved_guides(request):
    try:
        data = json.loads(request.body)
        ids = data.get("guide_ids", [])
        if not isinstance(ids, list):
            raise ValueError
    except (json.JSONDecodeError, ValueError):
        return HttpResponseBadRequest("Invalid payload")
    profile = request.user.profile
    profile.saved_guides_manual = ids
    profile.save(update_fields=["saved_guides_manual"])
    return JsonResponse({"guide_ids": profile.saved_guides_manual})


@login_required
@require_POST
def update_profile_trips(request):
    try:
        data = json.loads(request.body)
        ids = data.get("trip_ids", [])
        if not isinstance(ids, list):
            raise ValueError
    except (json.JSONDecodeError, ValueError):
        return HttpResponseBadRequest("Invalid payload")
    profile = request.user.profile
    profile.trips_manual = ids
    profile.save(update_fields=["trips_manual"])
    return JsonResponse({"trip_ids": profile.trips_manual})


# ---------------------------------------------------------------------
# Generic owner-curated widgets data (GET/POST)
# ---------------------------------------------------------------------

@login_required
@require_http_methods(["GET", "POST"])
def profile_widget_data(request, key):
    profile = request.user.profile
    data = profile.profile_widgets_data or {}

    if request.method == "GET":
        value = data.get(key, {} if key in ("favorites", "style", "impact", "collab") else [])
        return JsonResponse(value, safe=isinstance(value, dict))

    try:
        payload = json.loads(request.body)
    except json.JSONDecodeError:
        return HttpResponseBadRequest("Invalid JSON")

    data[key] = payload
    profile.profile_widgets_data = data
    profile.save(update_fields=["profile_widgets_data"])
    return JsonResponse({"ok": True})


# ---------------------------------------------------------------------
# Profile stats / Insights / Topics
# ---------------------------------------------------------------------

@login_required
def profile_stats(request):
    user = request.user

    reviews_qs = Review.objects.filter(user=user, status="approved")
    total_reviews = reviews_qs.count()
    avg_worthiness = reviews_qs.aggregate(avg=Avg("trip_worthiness"))["avg"] or 0

    today = timezone.localdate()
    upcoming_trips = Trip.objects.filter(user=user, start_date__gte=today).count()

    profile = user.profile
    manual = set(profile.countries_manual or [])
    upcoming_countries = set(
        Trip.objects.filter(user=user, start_date__gte=today).values_list("destination", flat=True)
    )
    countries_visited = len(manual | upcoming_countries)

    return JsonResponse({
        "total_reviews": total_reviews,
        "avg_trip_worthiness": round(float(avg_worthiness), 1),
        "countries_visited": countries_visited,
        "upcoming_trips": upcoming_trips,
    })


@login_required
def profile_insights(request):
    profile = request.user.profile
    data = (profile.profile_widgets_data or {}).get("insights", [])
    return JsonResponse(data, safe=False)


@login_required
@require_POST
def update_profile_insights(request):
    profile = request.user.profile
    try:
        payload = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return HttpResponseBadRequest("Invalid JSON")

    store = profile.profile_widgets_data or {}
    store["insights_config"] = {
        "visible_ids": payload.get("visible_ids", []),
        "max_items": payload.get("max_items", 6),
        "show_dates": bool(payload.get("show_dates", True)),
    }
    profile.profile_widgets_data = store
    profile.save(update_fields=["profile_widgets_data"])
    return JsonResponse(store["insights_config"])


@login_required
@require_http_methods(["GET", "POST"])
def profile_topics(request):
    profile = request.user.profile
    store = profile.profile_widgets_data or {}

    if request.method == "GET":
        payload = store.get("topics") or {}
        if isinstance(payload, list):
            payload = {"topics": payload, "config": {}}
        topics = payload.get("topics") or []
        config = payload.get("config") or {}
        return JsonResponse({"topics": topics, "config": config})

    try:
        body = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return HttpResponseBadRequest("Invalid JSON")

    topics = body.get("topics", [])
    config = body.get("config", {})

    if not isinstance(topics, list):
        return HttpResponseBadRequest("'topics' must be a list")

    norm_topics = []
    for item in topics:
        if isinstance(item, str):
            norm_topics.append({"title": item, "blurb": "", "icon": ""})
        elif isinstance(item, dict):
            norm_topics.append({
                "title": item.get("title", "")[:200],
                "blurb": item.get("blurb", "")[:400],
                "icon": item.get("icon", "")[:8],
            })
        else:
            return HttpResponseBadRequest("Invalid topic item")

    if not isinstance(config, dict):
        config = {}

    store["topics"] = {
        "topics": norm_topics,
        "config": {
            "layout": config.get("layout", "chips"),
            "showBlurb": bool(config.get("showBlurb", True)),
            "showAskButtons": bool(config.get("showAskButtons", True)),
            "maxItems": int(config.get("maxItems", 12)),
            "ctaLabel": str(config.get("ctaLabel", "Ask")),
            "contactUrl": str(config.get("contactUrl", "/contact")),
        },
    }
    profile.profile_widgets_data = store
    profile.save(update_fields=["profile_widgets_data"])
    return JsonResponse(store["topics"])


# ---------------------------------------------------------------------
# Billing placeholder
# ---------------------------------------------------------------------

@require_POST
@csrf_protect
def create_checkout_session(request):
    return JsonResponse({"ok": True, "url": "/billing/not-configured/"}, status=200)


# ---------------------------------------------------------------------
# Messaging preferences (crew-only / no-one)
# ---------------------------------------------------------------------

@login_required
def edit_messaging_prefs(request):
    prof = request.user.profile
    if request.method == "POST":
        form = MessagingPrefsForm(request.POST, instance=prof)
        if form.is_valid():
            form.save()
            messages.success(request, "Messaging preferences updated.")
            return redirect("users:edit_messaging_prefs")
    else:
        form = MessagingPrefsForm(instance=prof)
    return render(request, "users/edit_messaging_prefs.html", {"form": form})


# ---------------------------------------------------------------------
# Public-profile editing (curated form) + React editor host
# ---------------------------------------------------------------------

@login_required
def edit_public_profile(request):
    """
    Simple curated form for the public profile fields (display_name, tagline, etc.).
    """
    from .forms import PublicProfileForm  # local import to avoid circulars during startup
    profile, _ = Profile.objects.get_or_create(user=request.user)
    form = PublicProfileForm(request.POST or None, request.FILES or None, instance=profile)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Your public profile has been updated!")
        return redirect("users:public_profile", slug=profile.public_slug)
    return render(request, "users/edit_public_profile.html", {"form": form, "profile": profile})


@login_required
def public_profile_editor(request):
    """
    Minimal template that mounts the React editor app and hydrates via bootstrap_json.
    """
    profile = request.user.profile
    bootstrap = _build_profile_bootstrap(profile)
    return render(
        request,
        "users/edit_public_profile_react.html",
        {"bootstrap_json": mark_safe(json.dumps(bootstrap))}
    )