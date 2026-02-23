# guides/utils.py
import re
import json
import logging
from typing import Any, Dict, List, Optional

import requests
from bs4 import BeautifulSoup

import httpx
from openai import OpenAI

from django.conf import settings
from reviews.models import Review

logger = logging.getLogger(__name__)

MODEL_GUIDE = getattr(settings, "OPENAI_MODEL_GUIDE", "gpt-4o-mini") or "gpt-4o-mini"

# ============================================================
# OpenAI client (LAZY INIT — prevents startup/collectstatic crashes)
# ============================================================

_client: Optional[OpenAI] = None


def get_openai_client() -> OpenAI:
    """
    Lazily create the OpenAI client.
    Prevents crashes during:
    - collectstatic
    - admin startup
    - migrations
    - management commands

    Also enforces timeouts + retries so Cloud Run requests don't hang.
    """
    global _client
    if _client is None:
        api_key = getattr(settings, "OPENAI_API_KEY", "") or ""
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is not set")

        _client = OpenAI(
            api_key=api_key,
            organization=getattr(settings, "OPENAI_ORG_ID", None) or None,
            project=getattr(settings, "OPENAI_PROJECT_ID", None) or None,
            # Prevent long hangs that cause Cloud Run 500/timeouts
            timeout=httpx.Timeout(20.0, connect=5.0, read=20.0, write=20.0),
            max_retries=2,
        )
    return _client


# ============================================================
# Parsing helpers
# ============================================================

_TIME_RANGE_RE = re.compile(
    r"(?P<start>\d{1,2}(?::\d{2})?\s*(?:[APap][Mm])?)\s*[-–—]\s*"
    r"(?P<end>\d{1,2}(?::\d{2})?\s*(?:[APap][Mm])?)\s*:?\s*(?P<title>.+)$"
)


def _to_24h(hhmm: str) -> Optional[str]:
    if not hhmm:
        return None
    s = hhmm.strip().lower().replace(".", ":")
    m = re.match(r"^\s*(\d{1,2})(?::(\d{2}))?\s*([ap]m)\s*$", s)
    if m:
        H = int(m.group(1))
        M = int(m.group(2) or 0)
        ap = m.group(3)
        if ap == "pm" and H != 12:
            H += 12
        if ap == "am" and H == 12:
            H = 0
        return f"{H:02d}:{M:02d}"
    m = re.match(r"^\s*(\d{1,2})(?::(\d{2}))?\s*$", s)
    if m:
        H = int(m.group(1))
        M = int(m.group(2) or 0)
        return f"{H:02d}:{M:02d}"
    return None


def _clean_title(s: str) -> str:
    s = (s or "").strip().lstrip("-•* ").replace("**", "").replace("`", "")
    return s.split(":", 1)[0].strip()


# ============================================================
# Guide generation (robust, with reprompt + packing fallback)
# ============================================================

def generate_custom_travel_guide(trip_data: Dict[str, Any]) -> str:
    """
    Generate a full markdown guide with guaranteed sections.
    If 'Daily Itinerary' is missing/unparsable, reprompt and then inject fallback.
    Enforces Packing List with **Essentials** / **Optional**.
    """
    try:
        days_int = int(str(trip_data.get("days", 1)) or 1)
    except Exception:
        days_int = 1

    cities = str(trip_data.get("cities") or "").strip()

    interests = trip_data.get("interests") or []
    if isinstance(interests, str):
        interests = [interests]

    system_msg = {
        "role": "system",
        "content": (
            "You are Roamly’s AI guide generator. You MUST output a markdown guide that contains EXACTLY these "
            "top-level headers, in this order:\n"
            "## Daily Itinerary\n"
            "## Hotel Recommendations\n"
            "## Restaurant Suggestions\n"
            "## Must-Do Activities\n"
            "## Hidden Gems\n"
            "## What to Avoid\n"
            "## Packing List\n"
            "## Safety/Travel Tips\n\n"
            "Under '## Daily Itinerary', you MUST include Day-by-Day blocks (Day 1, Day 2, ... up to the trip length). "
            "Each day should include a one-line overview and a schedule spanning roughly 08:00–20:00, with timed items "
            "formatted as `HH:MM–HH:MM Activity Title` (24-hour preferred; 12-hour accepted). "
            "Under '## Packing List', you MUST provide bold subheaders '**Essentials**' and '**Optional**' "
            "with bullet items under each. Keep it concise and practical."
        ),
    }

    user_msg = {
        "role": "user",
        "content": f"""
Based on the following trip preferences, write the guide:

- Travel Type: {trip_data.get('travel_type', '')}
- Cities: {cities}
- Month: {trip_data.get('month', '')}
- Number of Days: {trip_data.get('days', '')}
- Interests: {', '.join(interests)}
- Accommodation Type: {trip_data.get('accommodation_type', '')}
- Budget: ${trip_data.get('budget', '')}
- Number of Adults: {trip_data.get('adults', '')}
- Number of Kids: {trip_data.get('kids', '')} (Ages: {trip_data.get('kids_ages', '')})
- Tour Style: {trip_data.get('tour_preference', '')}% Guided
- Transportation: {trip_data.get('transportation', '')}
- Travel Pace: {trip_data.get('pace', '')}

Formatting rules to FOLLOW STRICTLY:
- Use the exact headers listed in the system message, in that order.
- Under '## Daily Itinerary', produce Day 1..Day {days_int}. If multiple cities, reflect them per day if appropriate.
- For each day, include a short 1-line overview plus timed items so the schedule covers ~08:00–20:00.
- Under '## Packing List', include **Essentials** and **Optional** subheaders with bullet items.
- If a category is weak, still include it with at least one entry (you may write 'No recommendations available' if truly nothing).
""",
    }

    try:
        client = get_openai_client()
        resp = client.chat.completions.create(
            model=MODEL_GUIDE,
            messages=[system_msg, user_msg],
            temperature=0.2,
        )
        guide_text = (resp.choices[0].message.content or "").strip()
    except Exception as e:
        logger.error("OpenAI error on full guide: %s", e)
        return _synthetic_full_guide(trip_data)

    # Validate 'Daily Itinerary'
    if not extract_daily_itinerary(guide_text):
        logger.info("Daily Itinerary incomplete—reprompting itinerary only.")
        follow_up = (
            f"Please output ONLY the section:\n\n"
            f"## Daily Itinerary\n"
            f"Day 1: <1-line overview>\n"
            f"08:00–10:00 <activity>\n"
            f"10:30–12:00 <activity>\n"
            f"13:00–15:00 <activity>\n"
            f"16:00–18:00 <activity>\n"
            f"18:30–20:00 <activity>\n"
            f"(Continue through Day {days_int})"
        )
        try:
            client = get_openai_client()
            resp2 = client.chat.completions.create(
                model=MODEL_GUIDE,
                messages=[
                    {"role": "assistant", "content": guide_text},
                    {"role": "user", "content": follow_up},
                ],
                temperature=0,
            )
            addon = (resp2.choices[0].message.content or "").strip()

            if "## Daily Itinerary" not in guide_text:
                guide_text = addon + "\n\n" + guide_text
            else:
                guide_text = guide_text + "\n\n" + addon

            if not extract_daily_itinerary(guide_text):
                logger.info("Daily Itinerary still weak — injecting synthetic itinerary.")
                guide_text = _inject_synthetic_itinerary(guide_text, days_int)
        except Exception as e2:
            logger.error("OpenAI error on itinerary-only reprompt: %s", e2)
            guide_text = _inject_synthetic_itinerary(guide_text, days_int)

    # Ensure Packing List has bold subheaders + content
    pkg = extract_structured_packing_list(guide_text)
    if "## Packing List" not in guide_text or not pkg.get("essentials"):
        pack = (
            "## Packing List\n"
            "**Essentials**\n"
            "- Passport/ID\n"
            "- Comfortable walking shoes\n"
            "- Weather-appropriate clothing\n"
            "- Phone + charger + adapters\n"
            "**Optional**\n"
            "- Camera\n"
            "- Reusable water bottle\n"
            "- Light jacket/umbrella\n"
        )
        if "## Packing List" in guide_text:
            guide_text = guide_text + "\n\n" + pack
        else:
            if "## Safety/Travel Tips" in guide_text:
                guide_text = guide_text.replace(
                    "## Safety/Travel Tips", pack + "\n\n## Safety/Travel Tips"
                )
            else:
                guide_text = guide_text + "\n\n" + pack

    return guide_text


# ============================================================
# Synthetic fallbacks
# ============================================================

def _synthetic_full_guide(trip_data: Dict[str, Any]) -> str:
    try:
        days_int = int(str(trip_data.get("days", 1)) or 1)
    except Exception:
        days_int = 1
    city = str(trip_data.get("cities") or "Destination").strip() or "Destination"

    blocks = ["## Daily Itinerary"]
    for i in range(1, days_int + 1):
        blocks.append(
            f"Day {i}: Highlights around {city}.\n"
            "08:00–10:00 Morning activity\n"
            "10:30–12:00 Late morning stop\n"
            "13:00–15:00 Afternoon activity\n"
            "16:00–18:00 Late afternoon activity\n"
            "18:30–20:00 Evening plan"
        )

    return (
        "\n\n".join(blocks) + "\n\n"
        "## Hotel Recommendations\n- No recommendations available\n\n"
        "## Restaurant Suggestions\n- No recommendations available\n\n"
        "## Must-Do Activities\n- No recommendations available\n\n"
        "## Hidden Gems\n- No recommendations available\n\n"
        "## What to Avoid\n- Tourist scams near major sites\n\n"
        "## Packing List\n**Essentials**\n- Passport\n- Shoes\n**Optional**\n- Hat\n- Water bottle\n\n"
        "## Safety/Travel Tips\n- Stay aware of your surroundings."
    )


def _inject_synthetic_itinerary(guide_text: str, days_int: int) -> str:
    synthetic = ["## Daily Itinerary"]
    for i in range(1, days_int + 1):
        synthetic.append(
            f"Day {i}: Overview of main sights.\n"
            "08:00–10:00 Morning highlight\n"
            "10:30–12:00 Museum or tour\n"
            "13:00–15:00 Neighborhood walk\n"
            "16:00–18:00 Landmark visit\n"
            "18:30–20:00 Dinner or show"
        )
    if "## Daily Itinerary" in guide_text:
        return guide_text + "\n\n" + "\n\n".join(synthetic)
    return "\n\n".join(synthetic) + "\n\n" + guide_text


# ============================================================
# Section extractors (robust)
# ============================================================

def extract_daily_itinerary(itext: str) -> List[Dict[str, Any]]:
    found_header = False
    section = None
    for header in ("## Daily Itinerary", "## Day-by-Day Itinerary"):
        if header in itext:
            section = itext.split(header, 1)[1]
            found_header = True
            break
    if section is None:
        section = itext

    if found_header:
        m = re.search(r"^##\s", section, flags=re.MULTILINE)
        if m:
            section = section[:m.start()]

    section = section.replace("**", "")

    day_re = re.compile(
        r"^\s*(?:[-*•]\s*)?(?:#{1,6}\s*)?Day\s+(?P<days>\d+(?:-\d+)?)\s*[:\-]\s*(?P<head>.+)$",
        flags=re.MULTILINE,
    )

    entries: List[Dict[str, Any]] = []
    matches = list(day_re.finditer(section))
    if not matches:
        logger.info("extract_daily_itinerary found 0 entries.")
        return []

    for idx, dm in enumerate(matches):
        start = dm.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(section)
        block = section[start:end]

        days = dm.group("days").strip()
        head = dm.group("head").strip()

        city = ""
        if "—" in head:
            left, _ = head.split("—", 1)
            if len(left.strip().split()) <= 6:
                city = left.strip()
        elif " - " in head:
            left, _ = head.split(" - ", 1)
            if len(left.strip().split()) <= 6:
                city = left.strip()

        events: List[Dict[str, str]] = []
        plan_lines: List[str] = []

        for ln in block.splitlines():
            ln = ln.strip().lstrip("-*• ").replace("**", "").replace("`", "")
            if not ln:
                continue
            tm = _TIME_RANGE_RE.search(ln)
            if tm:
                st = _to_24h(tm.group("start"))
                et = _to_24h(tm.group("end"))
                title = tm.group("title").lstrip(":–—- ").strip()
                if st and et and st < et:
                    events.append({"start": st, "end": et, "title": title})
            else:
                plan_lines.append(ln)

        plan = " ".join(plan_lines).strip()
        entries.append({"days": days, "city": city, "plan": plan, "events": events})

    return entries


def extract_structured_hotels(itext: str, budget_level: str) -> List[str]:
    label_map = {
        "$": "Budget",
        "$$": "Mid-range",
        "$$$": "Premium",
        "$$$$": "Luxury",
        "$$$$$": "Ultra-luxury",
    }
    target = label_map.get(budget_level)

    if "## Hotel Recommendations" not in itext:
        return []
    section = itext.split("## Hotel Recommendations", 1)[1].split("##", 1)[0]

    all_hotels: List[str] = []
    matched: List[str] = []
    for line in section.splitlines():
        m = re.match(r"^\s*(?:[-*•]\s+|\d+\.\s+)(.*)$", line)
        if not m:
            continue
        item = re.sub(r"\*\*(.*?)\*\*", r"\1", m.group(1).strip())
        parts = re.split(r"\s*[:\-]\s*", item, maxsplit=1)
        if len(parts) == 2 and parts[0] in label_map.values():
            label, rest = parts
        else:
            label, rest = None, item
        name = _clean_title(rest)
        if name:
            all_hotels.append(name)
            if target and label == target:
                matched.append(name)

    return matched or all_hotels


def extract_structured_restaurants(itext: str) -> List[str]:
    header = None
    for h in ("## Restaurant Suggestions", "## Restaurant Recommendations"):
        if h in itext:
            header = h
            break
    if not header:
        return []

    section = itext.split(header, 1)[1].split("##", 1)[0]
    out: List[str] = []
    for line in section.splitlines():
        m = re.match(r"^\s*(?:[-*•]\s+|\d+\.\s+)(.*)$", line)
        if m:
            item = re.sub(r"\*\*(.*?)\*\*", r"\1", m.group(1).strip())
            out.append(_clean_title(item))

    return out


def extract_structured_activities(itext: str) -> List[str]:
    if "## Must-Do Activities" not in itext:
        return []
    section = itext.split("## Must-Do Activities", 1)[1].split("##", 1)[0]

    acts: List[str] = []
    for line in section.splitlines():
        m = re.match(r"^\s*(?:[-*•]\s+|\d+\.\s+)(.*)$", line)
        if m:
            acts.append(_clean_title(m.group(1)))

    return acts


def extract_structured_hidden_gems(itext: str) -> List[str]:
    if "## Hidden Gems" not in itext:
        return []
    section = itext.split("## Hidden Gems", 1)[1].split("##", 1)[0]

    gems: List[str] = []
    for line in section.splitlines():
        m = re.match(r"^\s*(?:[-*•]\s+|\d+\.\s+)(.*)$", line)
        if m:
            gems.append(_clean_title(m.group(1)))

    return gems


def extract_things_to_avoid(itext: str) -> List[str]:
    if "## What to Avoid" not in itext:
        return []
    section = itext.split("## What to Avoid", 1)[1].split("##", 1)[0]

    tips: List[str] = []
    for line in section.splitlines():
        raw = line.strip().lstrip("-*• ").replace("**", "")
        if raw:
            tips.append(raw)
    return tips


def extract_structured_packing_list(itext: str) -> Dict[str, List[str]]:
    if "## Packing List" not in itext:
        return {"essentials": [], "optional": []}
    section = itext.split("## Packing List", 1)[1]
    m = re.search(r"^##\s", section, flags=re.MULTILINE)
    if m:
        section = section[:m.start()]

    essentials: List[str] = []
    optional: List[str] = []

    if "**Essentials**" in section:
        ess = section.split("**Essentials**", 1)[1]
        ess = ess.split("**Optional**")[0] if "**Optional**" in ess else ess
        essentials = [
            re.sub(r"\*\*(.*?)\*\*", r"\1", l.strip()).lstrip("-*• ").strip()
            for l in ess.splitlines()
            if l.strip().startswith(("-", "*", "•"))
        ]

    if "**Optional**" in section:
        opt = section.split("**Optional**", 1)[1]
        optional = [
            re.sub(r"\*\*(.*?)\*\*", r"\1", l.strip()).lstrip("-*• ").strip()
            for l in opt.splitlines()
            if l.strip().startswith(("-", "*", "•"))
        ]

    if not essentials and not optional:
        bullets = [
            re.sub(r"\*\*(.*?)\*\*", r"\1", l.strip()).lstrip("-*• ").strip()
            for l in section.splitlines()
            if l.strip().startswith(("-", "*", "•"))
        ]
        mid = len(bullets) // 2
        essentials, optional = bullets[:mid], bullets[mid:]

    return {"essentials": essentials, "optional": optional}


# ============================================================
# GPT assist + scraping fallbacks used elsewhere
# ============================================================

def call_gpt_activities_and_gems(city: str, input_text: str) -> Dict[str, Any]:
    """
    Ask GPT to extract JSON top things + hidden gems.
    Returns empty lists on failure (never throws).
    """
    prompt = f"""
You are a travel assistant. Based on the following info about {city}, extract:
- 3 top things to do
- 3 hidden gems
Respond ONLY in JSON with this shape:
{{
  "top_things_to_do":[{{"title":"","description":""}}],
  "hidden_gems":[{{"title":"","description":""}}]
}}

Info:
{input_text}
"""
    try:
        client = get_openai_client()
        resp = client.chat.completions.create(
            model=MODEL_GUIDE,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
        )
        content = (resp.choices[0].message.content or "").strip()

        start, end = content.find("{"), content.rfind("}")
        if start < 0 or end < 0:
            logger.error("No JSON in GPT response for %s: %r", city, content)
            return {"top_things_to_do": [], "hidden_gems": []}

        snippet = content[start : end + 1]
        try:
            result = json.loads(snippet)
        except json.JSONDecodeError:
            logger.error("Invalid JSON from GPT for %s: %r", city, snippet)
            return {"top_things_to_do": [], "hidden_gems": []}

        if not isinstance(result, dict):
            return {"top_things_to_do": [], "hidden_gems": []}

        return {
            "top_things_to_do": result.get("top_things_to_do", []),
            "hidden_gems": result.get("hidden_gems", []),
        }
    except Exception as e:
        logger.error("call_gpt_activities_and_gems failed for %s: %s", city, e)
        return {"top_things_to_do": [], "hidden_gems": []}


def get_things_from_reviews(city: str) -> List[Dict[str, str]]:
    picks: List[Dict[str, str]] = []
    for r in Review.objects.filter(city_state_country__icontains=city):
        m = re.search(r"(?:visit|explore|went to|loved) (.*?)(?:[.!]|$)", r.content, re.IGNORECASE)
        if m:
            picks.append({"title": m.group(1).strip(), "description": "Based on a Roamly review."})
    return picks[:3]


def scrape_blog_for_city(city: str, timeout: int = 3) -> List[Dict[str, str]]:
    """
    Fail-fast scraping. Never throws. Returns [] quickly on any failure.
    NOTE: HTML scraping from Google is fragile; keep timeouts low.
    """
    headers = {"User-Agent": "Mozilla/5.0"}

    try:
        query = f"{city} best things to do blog"
        resp = requests.get(
            f"https://api.allorigins.win/raw?url=https://www.google.com/search?q={query}",
            timeout=timeout,
            headers=headers,
        )
        resp.raise_for_status()
    except Exception as e:
        logger.warning("Blog search failed for %s: %s", city, e)
        return []

    soup = BeautifulSoup(resp.text, "html.parser")
    raw_links = [a.get("href") for a in soup.select("a[href^='http']")]
    raw_links = [u for u in raw_links if u]

    seen, links = set(), []
    for url in raw_links:
        if url not in seen:
            seen.add(url)
            links.append(url)
        if len(links) == 2:
            break

    results: List[Dict[str, str]] = []
    for url in links:
        try:
            art = requests.get(url, timeout=timeout, headers=headers)
            art.raise_for_status()
            text = BeautifulSoup(art.text, "html.parser").get_text(separator=" ")[:200]
            results.append({"title": text.split(".")[0].strip(), "description": text[:100].strip()})
        except Exception as e:
            logger.warning("Failed to scrape blog %s: %s", url, e)

    return results


__all__ = [
    "get_openai_client",
    "generate_custom_travel_guide",
    "extract_daily_itinerary",
    "extract_structured_hotels",
    "extract_structured_restaurants",
    "extract_structured_activities",
    "extract_structured_hidden_gems",
    "extract_things_to_avoid",
    "extract_structured_packing_list",
    "call_gpt_activities_and_gems",
    "get_things_from_reviews",
    "scrape_blog_for_city",
]