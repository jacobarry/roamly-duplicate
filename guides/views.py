# guides/views.py
import logging
import importlib
from datetime import date, timedelta

from django.conf import settings
from django.urls import reverse
from django.apps import apps
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_http_methods
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponse
from django.template.loader import render_to_string
from django.core.mail import mail_admins
from django.db.models import Q
from django.db import transaction
from django.utils import timezone
from dateutil.relativedelta import relativedelta

from users.models import Profile
from .models import TravelGuide, SavedGuide
from .utils import (
    generate_custom_travel_guide,
    extract_daily_itinerary,
    extract_things_to_avoid,
    extract_structured_hotels,
    extract_structured_restaurants,
    extract_structured_packing_list,
    extract_structured_activities,
    extract_structured_hidden_gems,
)
from .google_places import (
    get_google_place_photo_url,
    get_google_hotel_details,
    get_google_restaurant_details,
)
from .unsplash import get_destination_image, get_image_for_term
from planner.models import Trip

logger = logging.getLogger(__name__)
image_cache = {}

# Hard caps to prevent Cloud Run timeouts due to many external API calls per request.
MAX_THINGS_TO_DO = int(getattr(settings, "GUIDES_MAX_THINGS_TO_DO", 3) or 3)
MAX_HIDDEN_GEMS = int(getattr(settings, "GUIDES_MAX_HIDDEN_GEMS", 3) or 3)
MAX_HOTELS = int(getattr(settings, "GUIDES_MAX_HOTELS", 3) or 3)
MAX_RESTAURANTS = int(getattr(settings, "GUIDES_MAX_RESTAURANTS", 3) or 3)

# Optional planner.Event placeholder if you reintroduce it later
try:
    Event = apps.get_model("planner", "Event")
except LookupError:
    Event = None


# -------------------------------------------------------------------
# Helper: WeasyPrint availability / import
# -------------------------------------------------------------------

def weasyprint_available() -> bool:
    """Return True if the weasyprint module can be imported."""
    try:
        importlib.import_module("weasyprint")
        return True
    except Exception:
        return False


def _import_weasyprint():
    """
    Try to import weasyprint. Returns the module or None.
    Logs the exception at DEBUG to avoid noisy logs on every request.
    """
    try:
        return importlib.import_module("weasyprint")
    except Exception:
        logger.debug("WeasyPrint not available in this environment.", exc_info=True)
        return None


# -------------------------------------------------------------------
# Quotas / Credits helpers
# -------------------------------------------------------------------

def _month_window(now=None):
    """Return (start_of_month, start_of_next_month)."""
    now = now or timezone.now()
    start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    end = start + relativedelta(months=1)
    return start, end


def _monthly_limit_for(profile: Profile):
    """
    Returns an integer monthly limit or None for unlimited.
    - Free: default to settings.FREE_MONTHLY_GUIDE_LIMIT (default 1)
    - Ad-Free: use settings.AD_FREE_MONTHLY_GUIDE_LIMIT; treat 0/None as unlimited
    """
    sub = (profile.subscription_type or "free")
    if sub == "ad_free":
        lim = getattr(settings, "AD_FREE_MONTHLY_GUIDE_LIMIT", None)
        return None if (lim in (None, 0)) else int(lim)
    return int(getattr(settings, "FREE_MONTHLY_GUIDE_LIMIT", 1))


def _quota_context(user):
    """
    Compute usage/limits/credits; returns a dict with:
      profile, is_ad_free (bool), monthly_limit (int|None),
      monthly_used (int), guide_credits (int)
    """
    profile, _ = Profile.objects.get_or_create(user=user)
    start, end = _month_window()
    monthly_limit = _monthly_limit_for(profile)
    monthly_used = TravelGuide.objects.filter(
        user=user, created_at__gte=start, created_at__lt=end
    ).count()
    return {
        "profile": profile,
        "is_ad_free": (profile.subscription_type == "ad_free"),
        "monthly_limit": monthly_limit,
        "monthly_used": monthly_used,
        "guide_credits": profile.guide_credits or 0,
    }


# -------------------------------------------------------------------
# External call wrappers (NEVER raise)
# -------------------------------------------------------------------

def _safe_destination_image(city: str) -> str:
    try:
        return get_destination_image(city) or "/static/images/fallback.jpg"
    except Exception:
        logger.exception("Destination image lookup failed for city=%r", city)
        return "/static/images/fallback.jpg"


def _safe_pick_image(term: str, city: str) -> str:
    """
    Best-effort image lookup with caching and hard failure protection.
    Priority:
      1) Google Places photo
      2) Unsplash term image
      3) Fallback
    """
    if not term:
        return "/static/images/fallback.jpg"
    if term in image_cache:
        return image_cache[term]

    url = None
    try:
        url = get_google_place_photo_url(term, city)
    except Exception:
        logger.exception("Google place photo lookup failed for term=%r city=%r", term, city)

    if not url:
        try:
            url = get_image_for_term(term)
        except Exception:
            logger.exception("Unsplash term image failed for term=%r", term)

    final = url or "/static/images/fallback.jpg"
    image_cache[term] = final
    return final


def _safe_hotel_details(name: str, city: str) -> dict:
    try:
        d = get_google_hotel_details(name, city)
        if isinstance(d, dict) and d:
            return d
    except Exception:
        logger.exception("Google hotel details failed for hotel=%r city=%r", name, city)
    return {"name": name, "description": "", "link": "#", "image": "/static/images/fallback.jpg", "website": ""}


def _safe_restaurant_details(name: str, city: str) -> dict:
    try:
        d = get_google_restaurant_details(name, city)
        if isinstance(d, dict) and d:
            return d
    except Exception:
        logger.exception("Google restaurant details failed for restaurant=%r city=%r", name, city)
    return {"name": name, "description": "", "link": "#", "image": "/static/images/fallback.jpg", "website": ""}


# -------------------------------------------------------------------
# Pages
# -------------------------------------------------------------------

@login_required
def guides_home(request):
    """List all saved guides (with optional search by ?q=)."""
    q = request.GET.get("q", "").strip()
    qs = TravelGuide.objects.filter(user=request.user)
    if q:
        qs = qs.filter(Q(city__icontains=q) | Q(season__icontains=q))
    return render(request, "guides/guides_home.html", {"user_guides": qs})


@login_required
@require_http_methods(["GET", "POST"])
def questionnaire_view(request):
    """
    GET  → show questionnaire form (with usage/credits context)
    POST → enforce monthly limit & credits, then generate guide and render result

    Important: this view is protected against Cloud Run timeouts by capping
    the number of downstream API calls and catching all external-call failures.
    """
    form_context = {
        "trip_types": [
            ("City", "city.svg"), ("Nature", "nature.svg"),
            ("Romantic", "romance.svg"), ("Family", "family.svg"),
            ("Beach", "beach.svg"), ("Cultural", "cultural.svg"),
        ],
        "main_interests": [
            ("Nature", "nature.svg"), ("Tours", "tours.svg"),
            ("Museums", "museums.svg"), ("Walking", "walking.svg"),
            ("Beaches", "beach.svg"), ("Festivals", "festivals.svg"),
            ("History", "history.svg"), ("Food", "food.svg"),
            ("Photography", "photography.svg"), ("Hidden Gems", "hidden_gems.svg"),
        ],
        "budget_levels": ["$", "$$", "$$$", "$$$$", "$$$$$"],
        "accommodation_types": ["Luxury Hotel", "Moderate Hotel", "Hostel", "Airbnb", "Other"],
        "transport_modes": [
            ("Walking", "walking.svg"),
            ("Public Transit", "public_transportation.svg"),
            ("Rental Car", "car.svg"),
        ],
        "pace_options": [
            ("Relaxed", "relax.svg"),
            ("Balanced", "walking.svg"),
            ("Adventure-Packed", "adventure.svg"),
        ],
    }

    # ----- Usage / Limits / Credits -----
    qc = _quota_context(request.user)
    monthly_limit_ui = qc["monthly_limit"] if qc["monthly_limit"] is not None else 999
    usage_ctx = {
        "monthly_limit": monthly_limit_ui,
        "monthly_used": qc["monthly_used"],
        "guide_credits": qc["guide_credits"],
        "is_ad_free": qc["is_ad_free"],
        "pdf_enabled": weasyprint_available(),
    }

    if request.method == "GET":
        return render(request, "guides/questionnaire.html", {**form_context, **usage_ctx})

    # ----- POST: collect inputs -----
    travel_type = request.POST.get("travel_type", "")
    location = request.POST.get("location", "").strip()
    month = request.POST.get("month", "").strip()
    days = request.POST.get("trip_length", "").strip()
    interests = request.POST.getlist("interests")
    budget = request.POST.get("budget", "")
    accommodation = request.POST.get("accommodation_type", "")
    adults = request.POST.get("adults", "1")
    kids = request.POST.get("kids", "0")
    kids_ages = request.POST.get("kids_ages", "")
    tour_pref = request.POST.get("tour_preference", "")
    transportation = request.POST.get("transportation", "")
    pace = request.POST.get("pace", "")

    if not (travel_type and location and month and days):
        messages.error(request, "Please complete all required fields.")
        return render(request, "guides/questionnaire.html", {**form_context, **usage_ctx})

    # Enforce monthly limit: require a credit if at/over the limit (unless unlimited)
    at_limit = (qc["monthly_limit"] is not None and qc["monthly_used"] >= qc["monthly_limit"])
    will_use_credit = False
    if at_limit:
        if qc["guide_credits"] <= 0:
            messages.error(
                request,
                "You’ve reached your monthly guide limit. Earn a Guide Credit by getting 5 reviews approved, "
                "or upgrade to Ad-Free."
            )
            return render(request, "guides/questionnaire.html", {**form_context, **usage_ctx})
        will_use_credit = True

    city = location.split(",")[0].strip()
    trip_data = {
        "travel_type": travel_type,
        "cities": city,
        "month": month,
        "days": days,
        "interests": interests,
        "budget": budget,
        "accommodation_type": accommodation,
        "adults": adults,
        "kids": kids,
        "kids_ages": kids_ages,
        "tour_preference": tour_pref,
        "transportation": transportation,
        "pace": pace,
    }

    # 1) Generate raw text (guarded)
    try:
        guide_text = generate_custom_travel_guide(trip_data)
    except Exception:
        logger.exception("Guide generation failed")
        messages.error(request, "We had trouble generating your guide. Please try again.")
        return render(request, "guides/questionnaire.html", {**form_context, **usage_ctx})

    # 2) Save/update TravelGuide and (if needed) consume a credit atomically
    with transaction.atomic():
        guide, _ = TravelGuide.objects.update_or_create(
            user=request.user,
            city=city,
            season=month,
            defaults={"content": guide_text, "raw_text": guide_text},
        )

        if will_use_credit:
            prof = Profile.objects.select_for_update().get(pk=qc["profile"].pk)
            if (prof.guide_credits or 0) <= 0:
                messages.error(
                    request,
                    "It looks like your Guide Credit was just used elsewhere. Please try again."
                )
                return render(request, "guides/questionnaire.html", {**form_context, **usage_ctx})
            prof.guide_credits = (prof.guide_credits or 0) - 1
            prof.save(update_fields=["guide_credits"])

    # 3) Extract sections
    daily_itinerary = extract_daily_itinerary(guide_text)

    hotels_raw = (extract_structured_hotels(guide_text, budget) or [])[:MAX_HOTELS]
    restaurants_raw = (extract_structured_restaurants(guide_text) or [])[:MAX_RESTAURANTS]
    activities_raw = (extract_structured_activities(guide_text) or [])[:MAX_THINGS_TO_DO]
    gems_raw = (extract_structured_hidden_gems(guide_text) or [])[:MAX_HIDDEN_GEMS]

    what_to_avoid = extract_things_to_avoid(guide_text)
    packing_list = extract_structured_packing_list(guide_text)

    things_to_do = [{"title": t, "image": _safe_pick_image(t, city), "description": ""} for t in activities_raw]
    hidden_gems = [{"title": g, "image": _safe_pick_image(g, city), "description": ""} for g in gems_raw]

    hotels = [_safe_hotel_details(h, city) for h in hotels_raw]
    restaurants = [_safe_restaurant_details(r, city) for r in restaurants_raw]

    messages.success(
        request,
        "Guide generated using 1 Guide Credit." if will_use_credit else "Guide generated."
    )

    # 4) Render
    return render(
        request,
        "guides/result.html",
        {
            "city": city,
            "month": month,
            "destination_image_url": _safe_destination_image(city),
            "daily_itinerary": daily_itinerary,
            "things_to_do": things_to_do,
            "hidden_gems": hidden_gems,
            "hotels": hotels,
            "restaurants": restaurants,
            "what_to_avoid": what_to_avoid,
            "packing_list": packing_list,
            "saved": False,
            "guide": guide,
            "pdf_enabled": weasyprint_available(),
            **usage_ctx,
        },
    )


@login_required
@require_http_methods(["POST"])
def toggle_save_guide(request, guide_id):
    """
    Toggle saved/unsaved and redirect back to referrer if available,
    otherwise to the guide page for this city/season.
    """
    guide = get_object_or_404(TravelGuide, id=guide_id, user=request.user)
    saved_obj, _ = SavedGuide.objects.get_or_create(user=request.user, guide=guide)
    saved_obj.saved = not saved_obj.saved
    saved_obj.save()

    ref = request.META.get("HTTP_REFERER")
    if ref:
        return redirect(ref)

    return redirect(
        f"{reverse('guides:city_guide', kwargs={'city': guide.city})}?season={guide.season or ''}"
    )


@login_required
def city_guide(request, city):
    """
    Show the most-recent NON-EMPTY guide for this city (optionally ?season=...).
    Protected against external-call failures and Cloud Run timeouts via caps.
    """
    season_q = request.GET.get("season")
    qs = TravelGuide.objects.filter(user=request.user, city__iexact=city)
    if season_q:
        qs = qs.filter(season__iexact=season_q)

    guides = list(qs.order_by("-created_at"))
    guide = next(
        (
            g
            for g in guides
            if (g.content and g.content.strip()) or (g.raw_text and g.raw_text.strip())
        ),
        None,
    )
    if not guide:
        messages.error(request, "Guide not found for this city/season.")
        return redirect("guides:home")

    guide_text = (guide.content or "").strip() or (guide.raw_text or "")
    month = guide.season

    daily_itinerary = extract_daily_itinerary(guide_text)

    hotels_raw = (extract_structured_hotels(guide_text, None) or [])[:MAX_HOTELS]
    restaurants_raw = (extract_structured_restaurants(guide_text) or [])[:MAX_RESTAURANTS]
    activities_raw = (extract_structured_activities(guide_text) or [])[:MAX_THINGS_TO_DO]
    gems_raw = (extract_structured_hidden_gems(guide_text) or [])[:MAX_HIDDEN_GEMS]

    what_to_avoid = extract_things_to_avoid(guide_text)
    packing_list = extract_structured_packing_list(guide_text)

    things_to_do = [{"title": t, "image": _safe_pick_image(t, city), "description": ""} for t in activities_raw]
    hidden_gems = [{"title": g, "image": _safe_pick_image(g, city), "description": ""} for g in gems_raw]

    hotels = [_safe_hotel_details(h, city) for h in hotels_raw]
    restaurants = [_safe_restaurant_details(r, city) for r in restaurants_raw]

    saved = SavedGuide.objects.filter(user=request.user, guide=guide, saved=True).exists()

    return render(
        request,
        "guides/result.html",
        {
            "city": city,
            "month": month,
            "destination_image_url": _safe_destination_image(city),
            "daily_itinerary": daily_itinerary,
            "things_to_do": things_to_do,
            "hidden_gems": hidden_gems,
            "hotels": hotels,
            "restaurants": restaurants,
            "what_to_avoid": what_to_avoid,
            "packing_list": packing_list,
            "saved": saved,
            "guide": guide,
            "pdf_enabled": weasyprint_available(),
        },
    )


# -------------------------------------------------------------------
# PDF
# -------------------------------------------------------------------

@login_required
def test_pdf_view(request):
    """
    Render the demo PDF. If WeasyPrint isn't installed, return HTML fallback.
    """
    html = render_to_string(
        "guides/guide_pdf.html",
        {
            "guide": None,
            "user": request.user,
            "city": "Demo City",
            "season": "Demo Season",
            "pdf_disabled": not weasyprint_available(),
        },
    )

    wp = _import_weasyprint()
    if not wp:
        return HttpResponse(html)

    pdf = wp.HTML(string=html, base_url=request.build_absolute_uri("/")).write_pdf()
    return HttpResponse(pdf, content_type="application/pdf")


@login_required
def export_guide_pdf(request, city):
    """
    Download a saved guide as PDF. Accepts optional ?season=
    Falls back to HTML when WeasyPrint isn't available.

    Fix: if season isn't provided, serve the latest guide for the city.
    """
    season = request.GET.get("season") or ""

    qs = TravelGuide.objects.filter(user=request.user, city__iexact=city)
    if season:
        qs = qs.filter(season=season)

    guide = get_object_or_404(qs.order_by("-created_at"))

    html = render_to_string(
        "guides/guide_pdf.html",
        {
            "guide": guide,
            "user": request.user,
            "city": city.title(),
            "season": guide.season,
            "pdf_disabled": not weasyprint_available(),
        },
    )

    wp = _import_weasyprint()
    if not wp:
        return HttpResponse(html)

    response = HttpResponse(content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{city}_{guide.season}.pdf"'
    wp.HTML(string=html, base_url=request.build_absolute_uri("/")).write_pdf(response)
    return response


# -------------------------------------------------------------------
# Misc / Planner handoff
# -------------------------------------------------------------------

@login_required
@require_http_methods(["POST"])
def report_error(request):
    """User-reported issue form."""
    city = request.POST.get("city", "Unknown")
    msg = request.POST.get("message", "").strip()
    if not msg:
        messages.error(request, "Please describe the issue.")
    else:
        mail_admins(f"[Roamly] Issue for {city}", msg)
        messages.success(request, "Thank you; we’ll investigate.")
    return redirect(request.META.get("HTTP_REFERER", "guides:home"))


@login_required
def trip_planner(request):
    """
    “Customize in Planner” → create/fetch a Trip for the latest guide and
    redirect into the React planner at /planner/<trip_id>/
    """
    guide = TravelGuide.objects.filter(user=request.user).order_by("-created_at").first()
    if not guide:
        messages.error(request, "Generate and save a guide first.")
        return redirect("guides:questionnaire")

    days = len(extract_daily_itinerary((guide.raw_text or guide.content or "")) or []) or 1
    start = date.today()
    end = start + timedelta(days=days - 1)

    trip, _ = Trip.objects.get_or_create(
        user=request.user,
        title=f"{guide.city} ({start:%Y-%m-%d})",
        destination=guide.city,
        start_date=start,
        end_date=end,
        defaults={"budget": "$$"},
    )
    return redirect("planner:trip-planner", trip_id=trip.id)


@login_required
def guide_to_planner(request, guide_id):
    """
    Handoff for a SPECIFIC guide → ensure a Trip exists for that city + itinerary length,
    then redirect to the React planner.
    """
    guide = get_object_or_404(TravelGuide, pk=guide_id, user=request.user)
    city = (guide.city or "").strip() or "Trip"

    body = (guide.content or "").strip() or (guide.raw_text or "")
    days = len(extract_daily_itinerary(body) or []) or 1
    start = date.today()
    end = start + timedelta(days=days - 1)

    trip, _ = Trip.objects.get_or_create(
        user=request.user,
        destination=city,
        start_date=start,
        end_date=end,
        defaults={"title": f"{city} ({start:%Y-%m-%d})", "budget": "$$"},
    )
    return redirect("planner:trip-planner", trip_id=trip.id)


def guides_landing(request):
    """
    Public landing / upsell.
    Note: standardized FREE_MONTHLY_GUIDE_LIMIT for UI consistency.
    """
    ctx = {
        "free_limit": getattr(settings, "FREE_MONTHLY_GUIDE_LIMIT", 1),
        "ad_free_limit": getattr(settings, "AD_FREE_MONTHLY_GUIDE_LIMIT", 3),
        "reviews_per_credit": getattr(settings, "GUIDE_REVIEWS_PER_CREDIT", 5),
        "pdf_enabled": weasyprint_available(),
    }
    return render(request, "guides/landing.html", ctx)


def public_home(request):
    ctx = {
        "free_limit": getattr(settings, "FREE_MONTHLY_GUIDE_LIMIT", 1),
        "ad_free_limit": getattr(settings, "AD_FREE_MONTHLY_GUIDE_LIMIT", None),
        "reviews_per_credit": getattr(settings, "GUIDE_REVIEWS_PER_CREDIT", 5),
        "pdf_enabled": weasyprint_available(),
    }
    return render(request, "guides/public_home.html", ctx)