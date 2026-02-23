# planner/views.py

import csv
import os
import math
import requests
from datetime import datetime, timedelta

from django.conf import settings
from django.db.models import Q
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.contrib import messages
from django.views.decorators.http import require_POST

from rest_framework import generics, permissions
from rest_framework.views import APIView
from rest_framework.response import Response

from .models import Trip, Suggestion, TripDayActivity
from .serializers import SuggestionSerializer, EventSerializer

# Guides + extractors
from guides.models import TravelGuide
from guides.utils import (
    extract_structured_hotels,
    extract_structured_restaurants,
    extract_structured_activities,
    extract_structured_hidden_gems,
    extract_daily_itinerary,
)

# Google Places helpers
from guides.google_places import text_search, place_details, photo_url

# Destination image fallback (Unsplash helper in your guides app)
from guides.unsplash import get_destination_image


# -------------------------------------------------------------------
# Constants / Config
# -------------------------------------------------------------------

HOTEL_TOKENS = ("hotel", "inn", "resort", "lodge", "hostel", "suites", "suite")
DM_URL = "https://maps.googleapis.com/maps/api/distancematrix/json"
GOOGLE_API_KEY = (
    getattr(settings, "GOOGLE_PLACES_API_KEY", "") or os.getenv("GOOGLE_PLACES_API_KEY", "")
)


# -------------------------------------------------------------------
# Seed / Enrich helpers
# -------------------------------------------------------------------

def _looks_like_hotel(name: str) -> bool:
    return any(tok in (name or "").lower() for tok in HOTEL_TOKENS)


def _seed_from_guide_if_empty(trip: Trip, user):
    """
    If a trip has no suggestions, seed from the newest TravelGuide for the destination.
    Also creates 'city' suggestions when itinerary exposes a per-day city label.
    """
    if Suggestion.objects.filter(trip=trip).exists():
        return

    guide = (
        TravelGuide.objects
        .filter(user=user, city__iexact=trip.destination)
        .order_by("-created_at")
        .first()
    )
    if not guide:
        return

    md = guide.raw_text or guide.content

    hotels      = extract_structured_hotels(md, trip.budget)
    restaurants = extract_structured_restaurants(md)
    activities  = extract_structured_activities(md)
    hidden_gems = extract_structured_hidden_gems(md)
    itinerary   = extract_daily_itinerary(md)

    bulk = []
    for h in hotels:
        bulk.append(Suggestion(trip=trip, category="hotel",      title=h, source="guide"))
    for r in restaurants:
        bulk.append(Suggestion(trip=trip, category="restaurant", title=r, source="guide"))
    for a in activities:
        bulk.append(Suggestion(trip=trip, category="activity",   title=a, source="guide"))
    for g in hidden_gems:
        bulk.append(Suggestion(trip=trip, category="hidden_gem", title=g, source="guide"))

    # Per-day city labels (if present)
    for e in itinerary:
        city = (e.get("city") or "").strip()
        if city:
            bulk.append(Suggestion(
                trip=trip, category="city",
                title=f"Day {e['days']}: {city}",
                source="guide",
            ))

    if bulk:
        Suggestion.objects.bulk_create(bulk)


def _normalize_and_enrich(trip: Trip):
    """
    - Relabel items under 'hotel' that clearly are cities → 'city'
    - If hotels/restaurants are thin, enrich from Places with details + photo
    """
    # Normalize guide mistakes: "Tokyo" under hotel → city
    for s in Suggestion.objects.filter(trip=trip, category="hotel"):
        if not _looks_like_hotel(s.title or ""):
            s.category = "city"
            s.save(update_fields=["category"])

    # City terms to use in enrichment queries
    city_labels = [s.title for s in Suggestion.objects.filter(trip=trip, category="city")]
    if not city_labels and trip.destination:
        city_labels = [trip.destination]

    real_hotels = Suggestion.objects.filter(trip=trip, category="hotel")
    real_restos = Suggestion.objects.filter(trip=trip, category="restaurant")

    if real_hotels.count() >= 3 and real_restos.count() >= 3:
        return

    for city in city_labels:
        # Hotels
        for res in text_search(f"best hotels in {city}") or []:
            name = (res.get("name") or "").strip()
            if not name or not _looks_like_hotel(name):
                continue
            place_id = res.get("place_id")
            details  = place_details(place_id) or {}
            website  = details.get("website", "")
            addr     = details.get("formatted_address", "")
            photos   = res.get("photos") or []
            photo    = photo_url(photos[0]["photo_reference"]) if photos else ""
            loc      = (res.get("geometry") or {}).get("location", {}) or {}
            lat      = loc.get("lat")
            lng      = loc.get("lng")

            Suggestion.objects.get_or_create(
                trip=trip, category="hotel", title=name,
                defaults={
                    "source": "places",
                    "lat": lat, "lng": lng,
                    "place_id": place_id,
                    "website": website,
                    "photo_url": photo,
                    "address": addr,
                }
            )

        # Restaurants
        for res in text_search(f"best restaurants in {city}") or []:
            name = (res.get("name") or "").strip()
            if not name:
                continue
            place_id = res.get("place_id")
            details  = place_details(place_id) or {}
            website  = details.get("website", "")
            addr     = details.get("formatted_address", "")
            photos   = res.get("photos") or []
            photo    = photo_url(photos[0]["photo_reference"]) if photos else ""
            loc      = (res.get("geometry") or {}).get("location", {}) or {}
            lat      = loc.get("lat")
            lng      = loc.get("lng")

            Suggestion.objects.get_or_create(
                trip=trip, category="restaurant", title=name,
                defaults={
                    "source": "places",
                    "lat": lat, "lng": lng,
                    "place_id": place_id,
                    "website": website,
                    "photo_url": photo,
                    "address": addr,
                }
            )


def _enrich_missing_by_title(trip: Trip):
    """
    For activity/hidden_gem suggestions missing details, look up by "title + city"
    and fill website / address / photo_url / lat/lng when possible.
    """
    city_labels = list(
        Suggestion.objects.filter(trip=trip, category="city").values_list("title", flat=True)
    )
    if not city_labels and trip.destination:
        city_labels = [trip.destination]

    needy = Suggestion.objects.filter(
        trip=trip, category__in=["activity", "hidden_gem"]
    ).filter(
        Q(photo_url="") | Q(website="") | Q(lat__isnull=True) | Q(lng__isnull=True) | Q(address="")
    )

    for s in needy:
        title = (s.title or "").strip()
        if not title:
            continue

        for city in city_labels or [""]:
            query = f"{title}, {city}".strip(", ")
            results = text_search(query) or []
            if not results:
                continue

            res = results[0]
            place_id = res.get("place_id")
            details  = place_details(place_id) or {}

            photos   = res.get("photos") or []
            photo    = photo_url(photos[0]["photo_reference"]) if photos else ""

            loc      = (res.get("geometry") or {}).get("location", {}) or {}
            lat      = loc.get("lat")
            lng      = loc.get("lng")

            updated = False
            if place_id and not s.place_id:
                s.place_id = place_id; updated = True
            if (details.get("website") or "") and not s.website:
                s.website = details.get("website"); updated = True
            if (details.get("formatted_address") or "") and not s.address:
                s.address = details.get("formatted_address"); updated = True
            if photo and not s.photo_url:
                s.photo_url = photo; updated = True
            if lat is not None and s.lat is None:
                s.lat = lat; updated = True
            if lng is not None and s.lng is None:
                s.lng = lng; updated = True

            if updated:
                s.source = s.source or "places"
                s.save()
            break  # stop after the first city label that hits


def _ensure_suggestions_seeded_and_enriched(trip: Trip, user):
    """
    Idempotent: seed from guide, normalize, enrich hotels/restaurants,
    THEN fill in activities/gems by title so hover cards have images/websites.
    """
    _seed_from_guide_if_empty(trip, user)
    _normalize_and_enrich(trip)
    _enrich_missing_by_title(trip)
    return Suggestion.objects.filter(trip=trip)


def _link_events_to_suggestions(trip: Trip):
    """
    Try to attach each TripDayActivity to an existing Suggestion by fuzzy title match
    (so the Event serializer can flatten website/photo into the response).
    """
    sugs = list(Suggestion.objects.filter(trip=trip))
    if not sugs:
        return

    sug_titles = [(s.id, (s.title or "").strip()) for s in sugs]
    sug_titles_lc = [(sid, t, t.lower()) for sid, t in sug_titles if t]

    updated = []
    for ev in TripDayActivity.objects.filter(trip=trip, suggestion__isnull=True):
        text = (getattr(ev, "notes", "") or "").strip()
        if not text:
            continue
        tlc = text.lower()
        match_id = None

        for sid, t, t_lc in sug_titles_lc:
            if t_lc == tlc or t_lc in tlc or tlc in t_lc:
                match_id = sid
                break

        if match_id:
            ev.suggestion_id = match_id
            updated.append(ev)

    if updated:
        TripDayActivity.objects.bulk_update(updated, ["suggestion"])


# -------------------------------------------------------------------
# Distance Matrix helpers (travel time chips)
# -------------------------------------------------------------------

def _haversine_meters(a_lat, a_lng, b_lat, b_lng):
    R = 6371000.0
    dlat = math.radians(b_lat - a_lat)
    dlon = math.radians(b_lng - a_lng)
    la1 = math.radians(a_lat)
    la2 = math.radians(b_lat)
    h = math.sin(dlat/2)**2 + math.cos(la1)*math.cos(la2)*math.sin(dlon/2)**2
    return 2 * R * math.asin(min(1.0, math.sqrt(h)))


def _dm_best(o_lat, o_lng, d_lat, d_lng):
    """Query Distance Matrix for walking & driving, return the fastest."""
    if not GOOGLE_API_KEY:
        return None
    best = None
    for mode in ("walking", "driving"):
        try:
            r = requests.get(
                DM_URL,
                params={
                    "origins":      f"{o_lat},{o_lng}",
                    "destinations": f"{d_lat},{d_lng}",
                    "mode":         mode,
                    "key":          GOOGLE_API_KEY,
                },
                timeout=8,
            )
            data = r.json()
            if data.get("status") != "OK":
                continue
            el = (data.get("rows") or [{}])[0].get("elements", [{}])[0]
            if el.get("status") != "OK":
                continue
            dist_m = (el.get("distance") or {}).get("value")
            dur_s  = (el.get("duration") or {}).get("value")
            if dist_m is None or dur_s is None:
                continue
            candidate = {
                "meters":  dist_m,
                "seconds": dur_s,
                "minutes": int(round(dur_s/60)),
                "mode":    "walk" if mode == "walking" else "drive",
            }
            if best is None or candidate["seconds"] < best["seconds"]:
                best = candidate
        except Exception:
            continue
    return best


def _dm_or_fallback(o_lat, o_lng, d_lat, d_lng):
    best = _dm_best(o_lat, o_lng, d_lat, d_lng)
    if best:
        return best
    m = _haversine_meters(o_lat, o_lng, d_lat, d_lng)
    if m <= 1500:
        mins = max(1, round((m/1000)/4.5*60))  # ~4.5 km/h walking
        return {"meters": int(m), "seconds": mins*60, "minutes": mins, "mode": "walk"}
    mins = max(2, round((m/1000)/35*60))      # ~35 km/h city driving
    return {"meters": int(m), "seconds": mins*60, "minutes": mins, "mode": "drive"}


# -------------------------------------------------------------------
# API: Suggestions
# -------------------------------------------------------------------

class SuggestionListCreateView(generics.ListCreateAPIView):
    serializer_class = SuggestionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        trip = get_object_or_404(Trip, pk=self.kwargs["trip_id"], user=self.request.user)

        # Manual reset: /suggestions/?refresh=1
        if self.request.query_params.get("refresh"):
            Suggestion.objects.filter(trip=trip).delete()

        return _ensure_suggestions_seeded_and_enriched(trip, self.request.user)

    def perform_create(self, serializer):
        trip = get_object_or_404(Trip, pk=self.kwargs["trip_id"], user=self.request.user)
        serializer.save(trip=trip)


# -------------------------------------------------------------------
# API: Events
# -------------------------------------------------------------------

class EventListCreateView(generics.ListCreateAPIView):
    serializer_class = EventSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        trip = get_object_or_404(Trip, pk=self.kwargs["trip_id"], user=self.request.user)

        # Ensure suggestions exist so we can link after seeding
        _ensure_suggestions_seeded_and_enriched(trip, self.request.user)

        qs = TripDayActivity.objects.filter(trip=trip).order_by("date", "start_time")
        if qs.exists():
            _link_events_to_suggestions(trip)
            return TripDayActivity.objects.filter(trip=trip).order_by("date", "start_time")

        # Seed events from latest guide
        guide = (
            TravelGuide.objects
            .filter(user=self.request.user, city__iexact=trip.destination)
            .order_by("-created_at")
            .first()
        )
        if not guide:
            return qs

        md = guide.raw_text or guide.content
        parsed = extract_daily_itinerary(md)
        if not parsed:
            return qs

        start_date = trip.start_date
        new_events = []

        for entry in parsed:
            first_day_str = str(entry.get("days", "1"))
            first_day = int(first_day_str.split("-")[0])  # "3-4" → 3
            date_i = start_date + timedelta(days=first_day - 1)

            events = entry.get("events") or []
            if events:
                for ev in events:
                    try:
                        st = datetime.strptime(ev["start"], "%H:%M").time()
                        et = datetime.strptime(ev["end"],   "%H:%M").time()
                    except Exception:
                        continue
                    new_events.append(TripDayActivity(
                        trip=trip, date=date_i, start_time=st, end_time=et,
                        notes=ev.get("title", "").strip(),
                    ))
            elif entry.get("plan"):
                st = datetime.strptime("09:00", "%H:%M").time()
                et = datetime.strptime("10:00", "%H:%M").time()
                new_events.append(TripDayActivity(
                    trip=trip, date=date_i, start_time=st, end_time=et,
                    notes=entry["plan"].strip(),
                ))

        if new_events:
            TripDayActivity.objects.bulk_create(new_events)

        _link_events_to_suggestions(trip)
        return TripDayActivity.objects.filter(trip=trip).order_by("date", "start_time")

    def perform_create(self, serializer):
        trip = get_object_or_404(Trip, pk=self.kwargs["trip_id"], user=self.request.user)
        serializer.save(trip=trip)


class EventDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    Supports PATCH (update times/description) and DELETE for a single event.
    """
    serializer_class = EventSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        trip = get_object_or_404(Trip, pk=self.kwargs["trip_id"], user=self.request.user)
        return TripDayActivity.objects.filter(trip=trip)


# -------------------------------------------------------------------
# API: Accurate travel times between consecutive events
# -------------------------------------------------------------------

class TravelTimesView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, trip_id):
        """
        Returns: { 'prevId->nextId': {meters, seconds, minutes, mode}, ... }
        for consecutive events (per day) that have suggestion.lat/lng.
        """
        trip = get_object_or_404(Trip, pk=trip_id, user=request.user)
        events = (
            TripDayActivity.objects
            .filter(trip=trip)
            .select_related("suggestion")
            .order_by("date", "start_time", "id")
        )

        results = {}
        prev_for_date = {}
        for ev in events:
            s = ev.suggestion
            lat = getattr(s, "lat", None) if s else None
            lng = getattr(s, "lng", None) if s else None

            if lat is None or lng is None:
                prev_for_date[ev.date] = None
                continue

            current = {"id": str(ev.id), "lat": float(lat), "lng": float(lng)}
            prev = prev_for_date.get(ev.date)
            if prev:
                edge = f"{prev['id']}->{current['id']}"
                try:
                    results[edge] = _dm_or_fallback(prev["lat"], prev["lng"], current["lat"], current["lng"])
                except Exception:
                    # Defensive fallback
                    m = _haversine_meters(prev["lat"], prev["lng"], current["lat"], current["lng"])
                    if m <= 1500:
                        mins = max(1, round((m/1000)/4.5*60))
                        results[edge] = {"meters": int(m), "seconds": mins*60, "minutes": mins, "mode": "walk"}
                    else:
                        mins = max(2, round((m/1000)/35*60))
                        results[edge] = {"meters": int(m), "seconds": mins*60, "minutes": mins, "mode": "drive"}
            prev_for_date[ev.date] = current

        return Response(results)


# -------------------------------------------------------------------
# Pages
# -------------------------------------------------------------------

@login_required
def planner_home(request):
    """
    Overview page with two entry points:
      - Start from scratch → start_trip
      - Start from a guide → recent guides list (handoff via guides:guide_to_planner)
    Also shows existing trips (like before).
    """
    trips = Trip.objects.filter(user=request.user).order_by("-created_at")
    recent_guides = TravelGuide.objects.filter(user=request.user).order_by("-created_at")[:6]
    return render(
        request,
        "planner/planner_home.html",
        {"trips": trips, "recent_guides": recent_guides},
    )


@login_required
def start_trip(request):
    if request.method == "POST":
        trip = Trip.objects.create(
            user=request.user,
            title=request.POST.get("title", ""),
            destination=request.POST.get("destination", ""),
            start_date=request.POST.get("start_date"),
            end_date=request.POST.get("end_date"),
            budget=request.POST.get("budget", "$$"),
        )
        return redirect("planner:trip_planner", trip_id=trip.id)
    return render(request, "planner/start_trip.html")


@login_required
def trip_planner(request, trip_id):
    """
    Render the planner shell (React mounts here). We only provide minimal
    server-rendered context + a safe cover image URL for the banner.
    """
    trip = get_object_or_404(Trip, pk=trip_id, user=request.user)

    # Build legacy day_slots (kept for compatibility with old template code)
    day_slots = []
    total_days = (trip.end_date - trip.start_date).days + 1
    for i in range(total_days):
        date_i = trip.start_date + timedelta(days=i)
        events = TripDayActivity.objects.filter(trip=trip, date=date_i)
        day_slots.append({
            "date": date_i,
            "events": [{
                "id": ev.id,
                "start_time": ev.start_time.strftime("%H:%M") if ev.start_time else "",
                "description": ev.notes,
            } for ev in events]
        })

    # -------- Safe cover photo resolution (NO .url unless a real file exists) --------
    cover_url = ""
    filefield = getattr(trip, "cover_photo", None)

    # Only use .url if there's a real file name
    if filefield and getattr(filefield, "name", ""):
        try:
            cover_url = filefield.url
        except ValueError:
            cover_url = ""  # No underlying file; fall through to guide/unsplash fallback

    # Fallback to the most recent guide's hero image (if your model has it)
    if not cover_url:
        guide = (TravelGuide.objects
                 .filter(user=request.user, city__iexact=trip.destination)
                 .order_by("-created_at")
                 .first())
        if guide and getattr(guide, "hero_image_url", ""):
            cover_url = guide.hero_image_url

    # Final fallback to Unsplash helper or static placeholder
    if not cover_url:
        cover_url = get_destination_image(trip.destination) or "/static/images/fallback.jpg"
    # ---------------------------------------------------------------------------

    return render(request, "planner/trip_planner.html", {
        "trip": trip,
        "day_slots": day_slots,
        "cover_url": cover_url,  # template uses data-cover-photo="{{ cover_url }}"
    })


# -------------------------------------------------------------------
# Export
# -------------------------------------------------------------------

@login_required
def export_planner_csv(request, trip_id):
    events = TripDayActivity.objects.filter(trip_id=trip_id).order_by("date", "start_time")
    resp = HttpResponse(content_type="text/csv")
    resp["Content-Disposition"] = f"attachment; filename=trip_{trip_id}.csv"
    writer = csv.writer(resp)
    writer.writerow(["Date", "Start Time", "Description", "Notes"])
    for ev in events:
        writer.writerow([
            getattr(ev.date, "isoformat", lambda: ev.date)(),
            ev.start_time.strftime("%H:%M") if ev.start_time else "",
            ev.notes or "",
            ev.notes or "",
        ])
    return resp


@login_required
@require_POST
def delete_trip(request, trip_id):
    trip = get_object_or_404(Trip, pk=trip_id, user=request.user)
    trip.delete()
    messages.success(request, "Trip deleted.")
    return redirect("planner:planner_home")


# -------------------------------------------------------------------
# Public landing (for non-logged visitors)
# -------------------------------------------------------------------

def planner_landing(request):
    return render(request, "planner/landing.html")