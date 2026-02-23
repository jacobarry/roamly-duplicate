# guides/places.py
import os
import logging
from typing import Any, Dict, List, Optional

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

TEXT_SEARCH_URL = "https://maps.googleapis.com/maps/api/place/textsearch/json"
PHOTO_URL = "https://maps.googleapis.com/maps/api/place/photo"


def _get_places_key() -> str:
    """
    Never hard-crash at import time.
    Reads from Django settings first, then falls back to env var.
    """
    return (getattr(settings, "GOOGLE_PLACES_API_KEY", "") or os.getenv("GOOGLE_PLACES_API_KEY", "")).strip()


def search_places(query: str, place_type: str = "establishment", city: str = "", timeout: int = 10) -> List[Dict[str, Any]]:
    """
    Google Places Text Search wrapper.
    Returns [] if missing key or error.
    """
    api_key = _get_places_key()
    if not api_key:
        logger.warning("[Google Places] Missing GOOGLE_PLACES_API_KEY (search_places).")
        return []

    if not query:
        return []

    params: Dict[str, Any] = {
        "query": f"{query} in {city}".strip() if city else query.strip(),
        "type": place_type,
        "key": api_key,
    }

    # (Optional) bias results toward a city center if you know it
    city_location_map = {
        "barcelona": {"lat": 41.3851, "lng": 2.1734},
        "paris": {"lat": 48.8566, "lng": 2.3522},
        "tokyo": {"lat": 35.6895, "lng": 139.6917},
        "lisbon": {"lat": 38.7223, "lng": -9.1393},
        "new york": {"lat": 40.7128, "lng": -74.0060},
    }
    loc = city_location_map.get((city or "").strip().lower())
    if loc:
        params["location"] = f"{loc['lat']},{loc['lng']}"
        params["radius"] = 10000

    try:
        r = requests.get(TEXT_SEARCH_URL, params=params, timeout=timeout)
        r.raise_for_status()
        data = r.json() or {}
        results = data.get("results", []) or []
        return results[:3]  # keep UI clean
    except Exception as e:
        logger.exception("[Google Places] search_places failed: %s", e)
        return []


def search_hotels(city: str) -> List[Dict[str, Any]]:
    return search_places("hotel", "lodging", city)


def search_restaurants(city: str) -> List[Dict[str, Any]]:
    return search_places("restaurant", "restaurant", city)


def get_photo_url(place: Dict[str, Any], maxwidth: int = 400) -> Optional[str]:
    """
    Takes a place result dict and returns a photo URL or None.
    IMPORTANT: Google uses 'photoreference' (not 'photo_reference').
    """
    api_key = _get_places_key()
    if not api_key:
        return None

    photos = place.get("photos") or []
    if not photos:
        return None

    ref = photos[0].get("photo_reference")
    if not ref:
        return None

    return f"{PHOTO_URL}?maxwidth={maxwidth}&photoreference={ref}&key={api_key}"


def get_place_url(place_id: str) -> str:
    return f"https://www.google.com/maps/place/?q=place_id:{place_id}"