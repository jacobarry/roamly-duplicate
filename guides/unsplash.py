# guides/unsplash.py
import requests
from django.conf import settings

UNSPLASH_API_URL = "https://api.unsplash.com/search/photos"

def get_destination_image(city):
    """Fetch a destination image for the given city (or None)."""
    return get_image_for_term(city)

def get_image_for_term(term, orientation="landscape"):
    """
    Fetch an Unsplash image URL for a given search term.
    Returns None if no key, no results, or an API error.
    """
    access_key = getattr(settings, "UNSPLASH_ACCESS_KEY", "") or ""
    if not access_key:
        # No key configured; let callers fall back
        print("[Unsplash] Missing UNSPLASH_ACCESS_KEY.")
        return None

    try:
        resp = requests.get(
            UNSPLASH_API_URL,
            params={
                "query": term,
                "client_id": access_key,
                "per_page": 1,
                "orientation": orientation
            },
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
        if data.get("results"):
            return data["results"][0]["urls"]["regular"]
        print(f"[Unsplash] No result for: {term!r}")
        return None
    except requests.HTTPError as e:
        # Most common: 401 Unauthorized due to bad/missing key
        print(f"[Unsplash] HTTP error for {term!r}: {e}")
        return None
    except Exception as e:
        print(f"[Unsplash] Error fetching image for {term!r}: {e}")
        return None
