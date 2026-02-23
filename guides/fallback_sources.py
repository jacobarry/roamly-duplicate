import logging
from django.db.models import Q
from reviews.models import Review
from .web_scraping import scrape_blogs_for_city
from .utils import call_gpt_activities_and_gems

logger = logging.getLogger(__name__)

def clean_and_limit(items, max_len=3):
    seen = set()
    cleaned = []
    for item in items:
        # skip if not a dict
        if not isinstance(item, dict):
            continue
        title = item.get("title", "").strip()
        desc  = item.get("description", "").strip()
        if title.lower() not in seen:
            seen.add(title.lower())
            cleaned.append({
                "title": title,
                "description": desc[:120] + ("..." if len(desc) > 120 else "")
            })
        if len(cleaned) >= max_len:
            break
    return cleaned

def get_ranked_activities_and_gems(city):
    """
    1) Try user reviews (city_state_country or place_name)
    2) Then scraped blogs
    3) Finally generic GPT fallback
    Always returns a dict with two lists.
    """
    # 1) From reviews
    qs = Review.objects.filter(
        Q(city_state_country__icontains=city) |
        Q(place_name__icontains=city)
    )
    texts = [r.content for r in qs if r.content and len(r.content) > 30]

    if len(texts) >= 3:
        logger.info("✅ Using Roamly reviews for activities")
        try:
            result = call_gpt_activities_and_gems(city, "\n".join(texts[:10]))
        except Exception as e:
            logger.error("GPT reviews error: %s", e)
            result = {}
        if not isinstance(result, dict):
            result = {}
        return {
            "top_things_to_do": clean_and_limit(result.get("top_things_to_do", [])),
            "hidden_gems":      clean_and_limit(result.get("hidden_gems", [])),
        }

    # 2) From blogs
    try:
        blog_items = scrape_blogs_for_city(city) or []
    except Exception as e:
        logger.warning("Blog scrape failed: %s", e)
        blog_items = []

    if blog_items:
        logger.info("🌐 Using scraped blog content")
        blob = "\n".join(
            f"{i.get('title','')}: {i.get('description','')}"
            for i in blog_items
            if isinstance(i, dict)
        )
        try:
            result = call_gpt_activities_and_gems(city, blob)
        except Exception as e:
            logger.error("GPT blog error: %s", e)
            result = {}
        if not isinstance(result, dict):
            result = {}
        return {
            "top_things_to_do": clean_and_limit(result.get("top_things_to_do", [])),
            "hidden_gems":      clean_and_limit(result.get("hidden_gems", [])),
        }

    # 3) Generic fallback
    logger.info("🤖 Falling back to generic GPT response")
    try:
        result = call_gpt_activities_and_gems(
            city,
            f"You are helping a traveler discover the best things in {city}."
        )
    except Exception as e:
        logger.error("GPT fallback error: %s", e)
        result = {}
    if not isinstance(result, dict):
        result = {}
    return {
        "top_things_to_do": clean_and_limit(result.get("top_things_to_do", [])),
        "hidden_gems":      clean_and_limit(result.get("hidden_gems", [])),
    }
