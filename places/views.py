# places/views.py
from __future__ import annotations

from datetime import timedelta
from typing import List
import math
import requests

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Count, Exists, OuterRef, Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods

from terminal.models import FeedItem, Reaction, Save, PostMedia

from .forms import PlaceClaimRequestForm
from .models import Place, PlaceBusinessProfile, PlaceClaimRequest, PlaceManager

# Optional (only used for "Added to Trips" metric)
try:
    from planner.models import TripDayActivity
except Exception:
    TripDayActivity = None


UA = getattr(settings, "PLACES_USER_AGENT", "Roamly/places (support@roamly.co)")
TIMEOUT = getattr(settings, "PLACES_HTTP_TIMEOUT", 6)

NOMINATIM_SEARCH_URL = "https://nominatim.openstreetmap.org/search"
NOMINATIM_LOOKUP_URL = "https://nominatim.openstreetmap.org/lookup"
PHOTON_URL = "https://photon.komoot.io/api"


# =============================================================================
# External search helpers (Nominatim + Photon)
# =============================================================================

def _nominatim_search(q: str) -> List[dict]:
    r = requests.get(
        NOMINATIM_SEARCH_URL,
        params={"q": q, "format": "json", "addressdetails": 1, "limit": 8},
        headers={"User-Agent": UA},
        timeout=TIMEOUT,
    )
    r.raise_for_status()
    return r.json() or []


def _photon_search(q: str) -> List[dict]:
    r = requests.get(
        PHOTON_URL,
        params={"q": q, "limit": 8},
        headers={"User-Agent": UA},
        timeout=TIMEOUT,
    )
    r.raise_for_status()
    data = r.json() or {}
    return data.get("features") or []


# =============================================================================
# APIs used by JS (autocomplete + resolve)
# =============================================================================

@require_GET
def autocomplete(request):
    q = (request.GET.get("q") or "").strip()
    if not q:
        return JsonResponse([], safe=False)

    results: list[dict] = []

    # ---- Nominatim suggestions ----
    try:
        for row in _nominatim_search(q):
            osm_id = str(row.get("osm_id") or "")
            osm_type = (row.get("osm_type") or "").lower()

            if osm_id and osm_type:
                ext_id = f"{osm_type[0].upper()}{osm_id}"
            else:
                ext_id = str(row.get("place_id") or osm_id or "")

            name = row.get("name") or row.get("display_name") or ""
            subtitle = row.get("display_name") or ""

            results.append(
                {
                    "source": Place.SOURCE_NOMINATIM,
                    "external_id": ext_id,
                    "name": name,
                    "subtitle": subtitle,
                    "lat": float(row.get("lat")),
                    "lon": float(row.get("lon")),
                }
            )
    except Exception:
        pass

    # ---- Photon suggestions ----
    try:
        for feat in _photon_search(q):
            props = feat.get("properties") or {}
            geom = feat.get("geometry") or {}
            coords = (geom.get("coordinates") or [None, None])
            lon = coords[0]
            lat = coords[1]

            name = props.get("name") or props.get("formatted") or ""
            subtitle = props.get("formatted") or ""
            ext_id = props.get("formatted") or props.get("name") or ""

            results.append(
                {
                    "source": Place.SOURCE_PHOTON,
                    "external_id": str(ext_id),
                    "name": name,
                    "subtitle": subtitle,
                    "lat": float(lat) if lat is not None else None,
                    "lon": float(lon) if lon is not None else None,
                }
            )
    except Exception:
        pass

    # ---- De-duplicate by (source, external_id) ----
    seen: set[tuple[str, str]] = set()
    cleaned: list[dict] = []
    for r in results:
        key = (r["source"], r["external_id"])
        if r["external_id"] and key not in seen:
            seen.add(key)
            cleaned.append(r)

    return JsonResponse(cleaned, safe=False)


@require_GET
def resolve(request):
    src = (request.GET.get("source") or "").lower()
    ext_id = (request.GET.get("external_id") or "").strip()
    if not src or not ext_id:
        raise Http404("Missing source or external_id")

    try:
        place = Place.objects.get(source=src, external_id=ext_id)
    except Place.DoesNotExist:
        if src == Place.SOURCE_NOMINATIM:
            r = requests.get(
                NOMINATIM_LOOKUP_URL,
                params={"osm_ids": ext_id, "format": "json", "addressdetails": 1},
                headers={"User-Agent": UA},
                timeout=TIMEOUT,
            )
            r.raise_for_status()
            payload = r.json() or []
            if not payload:
                raise Http404("Place not found in Nominatim")
            place = Place.from_nominatim(payload[0])

        elif src == Place.SOURCE_PHOTON:
            r = requests.get(
                PHOTON_URL,
                params={"q": ext_id, "limit": 1},
                headers={"User-Agent": UA},
                timeout=TIMEOUT,
            )
            r.raise_for_status()
            data = r.json() or {}
            feats = data.get("features") or []
            if not feats:
                raise Http404("Place not found in Photon")
            place = Place.from_photon(feats[0])

        else:
            raise Http404("Unknown place source")

    payload = {
        "id": place.id,
        "name": place.name,
        "display_name": place.display_name,
        "lat": place.lat,
        "lon": place.lon,
        "city": place.city,
        "state": place.state,
        "country": place.country,
        "country_code": place.country_code,
        "slug": place.slug,
    }
    return JsonResponse(payload)


# =============================================================================
# Permissions helpers
# =============================================================================

def user_can_manage_place(user, place: Place) -> bool:
    if not getattr(user, "is_authenticated", False):
        return False
    if getattr(user, "is_staff", False) or getattr(user, "is_superuser", False):
        return True
    return PlaceManager.objects.filter(place=place, user=user).exists()


def _require_manager(request, place: Place) -> None:
    if not request.user.is_authenticated:
        raise Http404()
    if not PlaceManager.objects.filter(place=place, user=request.user).exists():
        raise Http404()


def _haversine_meters(a_lat: float, a_lon: float, b_lat: float, b_lon: float) -> float:
    R = 6371000.0
    dlat = math.radians(b_lat - a_lat)
    dlon = math.radians(b_lon - a_lon)
    la1 = math.radians(a_lat)
    la2 = math.radians(b_lat)
    h = math.sin(dlat / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin(dlon / 2) ** 2
    return 2 * R * math.asin(min(1.0, math.sqrt(h)))


# =============================================================================
# Place detail page
# =============================================================================

def place_detail(request, slug: str):
    """
    Human-facing place page:
      /places/<slug>/

    V2:
      - Like/Save flags: has_cheered / has_packed
      - Verified enhancements:
          * featured_media (traveler photos)
          * insights + insights_30d (likes/saves/posts etc.)
    """
    place = get_object_or_404(Place, slug=slug)
    tab = (request.GET.get("tab") or "overview").lower()
    now = timezone.now()

    # Manager/claim state
    is_manager = False
    active_claim = None
    if request.user.is_authenticated:
        is_manager = PlaceManager.objects.filter(place=place, user=request.user).exists()
        active_claim = (
            PlaceClaimRequest.objects
            .filter(place=place, requester=request.user)
            .exclude(status=PlaceClaimRequest.Status.REJECTED)
            .order_by("-created_at")
            .first()
        )

    # Base posts
    base_posts = (
        FeedItem.objects
        .filter(place=place)
        .select_related("user", "user__profile", "place")
        .prefetch_related("media")
        .annotate(
            comments_count=Count("comments", distinct=True),
            cheers=Count(
                "reactions",
                filter=Q(reactions__kind=Reaction.Kind.CHEER),
                distinct=True,
            ),
        )
    )

    # Like/Save flags
    if request.user.is_authenticated:
        base_posts = base_posts.annotate(
            has_cheered=Exists(
                Reaction.objects.filter(
                    user=request.user,
                    feed_item_id=OuterRef("pk"),
                    kind=Reaction.Kind.CHEER,
                )
            ),
            has_packed=Exists(
                Save.objects.filter(
                    user=request.user,
                    feed_item_id=OuterRef("pk"),
                )
            ),
        )
    else:
        base_posts = base_posts.annotate(
            has_cheered=Exists(Reaction.objects.none()),
            has_packed=Exists(Save.objects.none()),
        )

    # Stats + trending
    stats = base_posts.aggregate(
        total_posts=Count("id", distinct=True),
        total_tips=Count("id", filter=Q(type="tip"), distinct=True),
        total_trips=Count("id", filter=Q(type="trip"), distinct=True),
        avg_rating=Avg("rating", filter=Q(type="trip", rating__gt=0)),
    )

    trending_here = (
        FeedItem.objects
        .filter(place=place, created_at__gte=now - timedelta(days=30))
        .select_related("user", "user__profile", "place")
        .prefetch_related("media")
        .annotate(
            cheers=Count(
                "reactions",
                filter=Q(reactions__kind=Reaction.Kind.CHEER),
                distinct=True,
            )
        )
        .order_by("-cheers", "-created_at")[:5]
    )

    # Tab filtering
    if tab == "tips":
        posts = base_posts.filter(type="tip").order_by("-created_at")
    elif tab == "trips":
        posts = base_posts.filter(type="trip").order_by("-created_at")
    elif tab == "posts":
        posts = base_posts.exclude(type="tip").order_by("-created_at")
    else:
        posts = base_posts.order_by("-created_at")[:12]

    # Business overlay + verified enhancements
    business = getattr(place, "business", None)

    featured_media = []
    insights = {}
    insights_30d = {}

    if business and getattr(business, "is_verified", False):
        featured_media = (
            PostMedia.objects
            .filter(feed_item__place=place)
            .select_related("feed_item")
            .order_by("-created_at")[:12]
        )

        insights = base_posts.aggregate(
            total_posts=Count("id", distinct=True),
            total_reviews=Count("id", filter=Q(type="trip"), distinct=True),
            avg_rating=Avg("rating", filter=Q(type="trip", rating__gt=0)),
            total_likes=Count(
                "reactions",
                filter=Q(reactions__kind=Reaction.Kind.CHEER),
                distinct=True,
            ),
            total_saves=Count("saves", distinct=True),
        )

        insights_30d = base_posts.filter(created_at__gte=now - timedelta(days=30)).aggregate(
            posts_30d=Count("id", distinct=True),
            reviews_30d=Count("id", filter=Q(type="trip"), distinct=True),
            likes_30d=Count(
                "reactions",
                filter=Q(reactions__kind=Reaction.Kind.CHEER),
                distinct=True,
            ),
            saves_30d=Count("saves", distinct=True),
        )

    return render(
        request,
        "places/place_detail.html",
        {
            "place": place,
            "tab": tab,
            "posts": posts,
            "stats": stats,
            "trending_here": trending_here,
            "is_manager": is_manager,
            "active_claim": active_claim,
            "business": business,
            "featured_media": featured_media,
            "insights": insights,
            "insights_30d": insights_30d,
        },
    )


# =============================================================================
# Claim flow
# =============================================================================

@login_required
def claim_place(request, slug: str):
    place = get_object_or_404(Place.objects.select_related("business"), slug=slug)

    if PlaceManager.objects.filter(place=place, user=request.user).exists():
        messages.info(request, "You already manage this place.")
        return redirect("places:detail", slug=place.slug)

    existing_active = (
        PlaceClaimRequest.objects.filter(place=place, requester=request.user)
        .exclude(status=PlaceClaimRequest.Status.REJECTED)
        .order_by("-created_at")
        .first()
    )
    if existing_active and existing_active.status == PlaceClaimRequest.Status.PENDING:
        messages.info(request, "You already have a claim request in progress.")
        return redirect("places:detail", slug=place.slug)

    if request.method == "POST":
        form = PlaceClaimRequestForm(request.POST, request.FILES)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.place = place
            obj.requester = request.user
            obj.status = PlaceClaimRequest.Status.PENDING
            obj.save()
            messages.success(request, "Claim request submitted. We’ll review it shortly.")
            return redirect("places:detail", slug=place.slug)
        messages.error(request, "Please correct the errors below.")
    else:
        form = PlaceClaimRequestForm(initial={"contact_email": getattr(request.user, "email", "")})

    return render(request, "places/claim_place.html", {"place": place, "form": form})


# =============================================================================
# Business dashboard + edit
# =============================================================================

@login_required
def business_dashboard(request, slug: str):
    place = get_object_or_404(Place.objects.select_related("business"), slug=slug)
    _require_manager(request, place)

    now = timezone.now()
    since_30 = now - timedelta(days=30)
    since_7 = now - timedelta(days=7)

    business, _ = PlaceBusinessProfile.objects.get_or_create(place=place)

    posts_qs = FeedItem.objects.filter(place=place)
    recent_posts = posts_qs.select_related("user", "place").order_by("-created_at")[:8]

    totals = {
        "total_posts": posts_qs.count(),
        "total_reviews": posts_qs.filter(type="trip").count(),
        "avg_rating": posts_qs.filter(type="trip", rating__gt=0).aggregate(v=Avg("rating"))["v"],
        "total_likes": Reaction.objects.filter(
            feed_item__place=place,
            kind=Reaction.Kind.CHEER,
        ).count(),
        "total_saves": Save.objects.filter(feed_item__place=place).count(),
    }

    posts_30 = posts_qs.filter(created_at__gte=since_30).count()
    posts_7 = posts_qs.filter(created_at__gte=since_7).count()

    likes_30 = Reaction.objects.filter(
        feed_item__place=place,
        kind=Reaction.Kind.CHEER,
        created_at__gte=since_30,
    ).count()

    saves_30 = Save.objects.filter(feed_item__place=place, created_at__gte=since_30).count()
    saves_7 = Save.objects.filter(feed_item__place=place, created_at__gte=since_7).count()

    unique_savers_30 = (
        Save.objects.filter(feed_item__place=place, created_at__gte=since_30)
        .values("user_id").distinct().count()
    )

    top_saved_posts_30 = (
        FeedItem.objects.filter(place=place, saves__created_at__gte=since_30)
        .annotate(save_count=Count("saves", distinct=True))
        .order_by("-save_count", "-created_at")[:5]
    )

    # Added-to-trips (optional best-effort)
    added = {"events_30": 0, "trips_30": 0, "users_30": 0}
    if TripDayActivity is not None:
        try:
            if place.lat is not None and place.lon is not None:
                d = 0.01  # bounding box prefilter
                events = (
                    TripDayActivity.objects
                    .select_related("trip", "suggestion")
                    .filter(
                        trip__created_at__gte=since_30,
                        suggestion__isnull=False,
                        suggestion__lat__isnull=False,
                        suggestion__lng__isnull=False,
                        suggestion__lat__gte=place.lat - d,
                        suggestion__lat__lte=place.lat + d,
                        suggestion__lng__gte=place.lon - d,
                        suggestion__lng__lte=place.lon + d,
                    )
                )

                trip_ids, user_ids = set(), set()
                hit_count = 0
                for ev in events:
                    s = ev.suggestion
                    dist = _haversine_meters(float(place.lat), float(place.lon), float(s.lat), float(s.lng))
                    if dist <= 250:
                        hit_count += 1
                        trip_ids.add(ev.trip_id)
                        user_ids.add(ev.trip.user_id)

                added["events_30"] = hit_count
                added["trips_30"] = len(trip_ids)
                added["users_30"] = len(user_ids)
        except Exception:
            pass

    checklist = [
        ("Logo", bool(business.logo_image)),
        ("Hero image", bool(business.hero_image)),
        ("Short description", bool((business.short_description or "").strip())),
        ("Website", bool((business.website_url or "").strip())),
        ("CTA button", bool((business.cta_text or "").strip() and (business.cta_url or "").strip())),
        ("Verified", bool(business.is_verified)),
    ]
    completion_pct = int(round(100 * (sum(1 for _, ok in checklist if ok) / max(1, len(checklist)))))

    return render(
        request,
        "places/business_dashboard.html",
        {
            "place": place,
            "business": business,
            "totals": totals,
            "recent_posts": recent_posts,
            "posts_30": posts_30,
            "posts_7": posts_7,
            "likes_30": likes_30,
            "saves_30": saves_30,
            "saves_7": saves_7,
            "unique_savers_30": unique_savers_30,
            "top_saved_posts_30": top_saved_posts_30,
            "added": added,
            "added_to_trips_count": added.get("trips_30", 0),
            "checklist": checklist,
            "completion_pct": completion_pct,
        },
    )


@login_required
def business_edit(request, slug: str):
    place = get_object_or_404(Place.objects.select_related("business"), slug=slug)
    _require_manager(request, place)

    business, _ = PlaceBusinessProfile.objects.get_or_create(place=place)

    from .forms import PlaceBusinessProfileForm

    if request.method == "POST":
        form = PlaceBusinessProfileForm(request.POST, request.FILES, instance=business)
        if form.is_valid():
            obj = form.save(commit=False)
            if hasattr(obj, "updated_by"):
                obj.updated_by = request.user
            obj.save()
            messages.success(request, "Business profile updated.")
            return redirect("places:business_dashboard", slug=place.slug)
        messages.error(request, "Please fix the errors below.")
    else:
        form = PlaceBusinessProfileForm(instance=business)

    return render(
        request,
        "places/business_edit.html",
        {"place": place, "business": business, "form": form},
    )


# =============================================================================
# Misc endpoints
# =============================================================================

@require_http_methods(["GET", "POST"])
def report_issue(request, slug: str):
    raise Http404("Report Issue is not enabled yet.")


# =============================================================================
# Optional verification flow (only if your project has these models/forms)
# =============================================================================

try:
    from .models import PlaceVerificationRequest
    from .forms import PlaceVerificationRequestForm
except Exception:
    PlaceVerificationRequest = None
    PlaceVerificationRequestForm = None


@login_required
@require_http_methods(["GET", "POST"])
def request_verification(request, slug: str):
    if PlaceVerificationRequest is None or PlaceVerificationRequestForm is None:
        raise Http404("Verification is not enabled.")

    place = get_object_or_404(Place.objects.select_related("business"), slug=slug)
    if not user_can_manage_place(request.user, place):
        raise Http404()

    business, _ = PlaceBusinessProfile.objects.get_or_create(place=place)
    if business.is_verified:
        messages.info(request, "This place is already verified.")
        return redirect("places:business_dashboard", slug=place.slug)

    existing = (
        PlaceVerificationRequest.objects
        .filter(place=place, requester=request.user, status=PlaceVerificationRequest.Status.PENDING)
        .order_by("-created_at")
        .first()
    )
    if existing and request.method == "GET":
        messages.info(request, "You already have a verification request pending.")
        return redirect("places:business_dashboard", slug=place.slug)

    if request.method == "POST":
        form = PlaceVerificationRequestForm(request.POST)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.place = place
            obj.requester = request.user
            obj.status = PlaceVerificationRequest.Status.PENDING
            obj.save()
            messages.success(request, "Verification request submitted. We’ll review it shortly.")
            return redirect("places:business_dashboard", slug=place.slug)
        messages.error(request, "Please fix the errors below.")
    else:
        form = PlaceVerificationRequestForm()

    return render(request, "places/request_verification.html", {"place": place, "business": business, "form": form})


@login_required
@require_http_methods(["POST"])
def approve_verification(request, slug: str):
    if PlaceVerificationRequest is None:
        raise Http404("Verification is not enabled.")
    if not request.user.is_staff:
        raise Http404()

    place = get_object_or_404(Place.objects.select_related("business"), slug=slug)
    business, _ = PlaceBusinessProfile.objects.get_or_create(place=place)

    business.is_verified = True
    if getattr(business, "tier", "free") == "free":
        business.tier = "pro"
        business.save(update_fields=["is_verified", "tier"])
    else:
        business.save(update_fields=["is_verified"])

    PlaceVerificationRequest.objects.filter(
        place=place,
        status=PlaceVerificationRequest.Status.PENDING
    ).update(status=PlaceVerificationRequest.Status.APPROVED, reviewed_at=timezone.now())

    messages.success(request, "Place verified.")
    return redirect("places:business_dashboard", slug=place.slug)