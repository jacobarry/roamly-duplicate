# guides/google_places.py
import os
import logging
from typing import List, Dict, Any, Optional

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

TEXT_SEARCH_URL = "https://maps.googleapis.com/maps/api/place/textsearch/json"
DETAILS_URL     = "https://maps.googleapis.com/maps/api/place/details/json"
PHOTO_URL       = "https://maps.googleapis.com/maps/api/place/photo"

DEFAULT_TIMEOUT = 10


def _get_key() -> str:
    """
    Resolve key at runtime (NOT import time) so different environments/commands
    don't crash or use stale values.
    """
    return (
        getattr(settings, "GOOGLE_PLACES_API_KEY", "") or os.getenv("GOOGLE_PLACES_API_KEY", "")
    ).strip()


def _has_key() -> bool:
    key = _get_key()
    if not key:
        logger.warning("[Google Places] Missing GOOGLE_PLACES_API_KEY.")
        return False
    return True


def _ok_or_log(data: Dict[str, Any], context: str) -> bool:
    """
    Google returns status like OK / ZERO_RESULTS / REQUEST_DENIED / OVER_QUERY_LIMIT / INVALID_REQUEST.
    We treat OK and ZERO_RESULTS as non-error; everything else logs.
    """
    status = (data or {}).get("status")
    if status in ("OK", "ZERO_RESULTS"):
        return True

    msg = (data or {}).get("error_message") or ""
    logger.error("[Google Places] %s failed: status=%s error=%s", context, status, msg)
    return False


def text_search(query: str) -> List[Dict[str, Any]]:
    """
    Google Places Text Search.
    Returns an empty list on error or if no key is present.
    """
    key = _get_key()
    if not key or not query:
        return []

    try:
        r = requests.get(
            TEXT_SEARCH_URL,
            params={"query": query, "key": key},
            timeout=DEFAULT_TIMEOUT,
        )
        r.raise_for_status()
        data = r.json() or {}

        if not _ok_or_log(data, f"text_search(query={query!r})"):
            return []

        return data.get("results", []) or []
    except Exception as e:
        logger.exception("[Google Places] text_search error for %r: %s", query, e)
        return []


def place_details(place_id: str, fields: str = "website,formatted_address,geometry") -> Dict[str, Any]:
    """
    Google Place Details for a given place_id.
    Returns an empty dict on error or if no key is present.
    """
    key = _get_key()
    if not key or not place_id:
        return {}

    try:
        r = requests.get(
            DETAILS_URL,
            params={"place_id": place_id, "key": key, "fields": fields},
            timeout=DEFAULT_TIMEOUT,
        )
        r.raise_for_status()
        data = r.json() or {}

        if not _ok_or_log(data, f"place_details(place_id={place_id!r})"):
            return {}

        return data.get("result", {}) or {}
    except Exception as e:
        logger.exception("[Google Places] place_details error for %r: %s", place_id, e)
        return {}


def photo_url(photo_reference: Optional[str], maxwidth: int = 800) -> str:
    """
    Build a public URL for a photo reference.
    Note: the query param is 'photoreference' (not 'photo_reference').
    Returns '' if ref/key missing.
    """
    key = _get_key()
    if not key or not photo_reference:
        return ""

    # IMPORTANT: photoreference is correct parameter name
    return f"{PHOTO_URL}?maxwidth={maxwidth}&photoreference={photo_reference}&key={key}"


# -------------------------------------------------------------------
# Convenience helpers (used by templates / seeding)
# -------------------------------------------------------------------

def get_google_place_photo_url(place_name: str, city: Optional[str] = None) -> Optional[str]:
    key = _get_key()
    if not key:
        return None

    query = f"{place_name}, {city}" if city else place_name

    results = text_search(query)
    if not results:
        logger.info("[Google Places] No results for: %s", query)
        return None

    photos = results[0].get("photos") or []
    if not photos:
        logger.info("[Google Places] No photos found for: %s", query)
        return None

    ref = photos[0].get("photo_reference")
    return photo_url(ref) if ref else None


def get_google_hotel_details(hotel_name: str, city: str) -> Optional[Dict[str, Any]]:
    key = _get_key()
    if not key:
        return None

    query = f"{hotel_name}, {city}"

    results = text_search(query)
    if not results:
        logger.info("[Google Places] No hotel found for: %s", query)
        return None

    hotel = results[0]
    photo_ref = ((hotel.get("photos") or [{}])[0] or {}).get("photo_reference")
    details = place_details(hotel.get("place_id") or "")

    # Fallbacks
    addr = details.get("formatted_address") or hotel.get("formatted_address") or ""
    website = details.get("website") or ""
    img = photo_url(photo_ref) if photo_ref else None

    # Safer link: include city context
    link_query = f"{hotel_name} {city}".strip()
    link = f"https://www.google.com/maps/search/?api=1&query={requests.utils.quote(link_query)}"

    return {
        "name": hotel_name,
        "description": addr,
        "link": link,
        "image": img or "/static/img/fallback.jpg",
        "website": website,
    }


def get_google_restaurant_details(restaurant_name: str, city: str) -> Optional[Dict[str, Any]]:
    key = _get_key()
    if not key:
        return None

    query = f"{restaurant_name}, {city}"

    results = text_search(query)
    if not results:
        logger.info("[Google Places] No restaurant found for: %s", query)
        return None

    place = results[0]
    photo_ref = ((place.get("photos") or [{}])[0] or {}).get("photo_reference")
    details = place_details(place.get("place_id") or "")

    addr = details.get("formatted_address") or place.get("formatted_address") or ""
    website = details.get("website") or ""
    img = photo_url(photo_ref) if photo_ref else None

    link_query = f"{restaurant_name} {city}".strip()
    link = f"https://www.google.com/maps/search/?api=1&query={requests.utils.quote(link_query)}"

    return {
        "name": restaurant_name,
        "description": addr,
        "link": link,
        "image": img or "/static/img/fallback.jpg",
        "website": website,
    }


__all__ = [
    "text_search",
    "place_details",
    "photo_url",
    "get_google_place_photo_url",
    "get_google_hotel_details",
    "get_google_restaurant_details",
]