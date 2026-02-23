import requests
from bs4 import BeautifulSoup
import re

def scrape_day_by_day_itinerary(city):
    search_query = f"{city} travel itinerary day by day site:blogspot.com OR site:medium.com"
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    google_search_url = "https://www.google.com/search"
    response = requests.get(google_search_url, params={"q": search_query}, headers=headers)

    if response.status_code != 200:
        return ["Unable to retrieve itinerary due to request error."]

    soup = BeautifulSoup(response.text, "html.parser")
    links = [a["href"] for a in soup.select("a") if a.get("href", "").startswith("/url?q=")]

    for link in links:
        try:
            full_url = re.search(r"/url\?q=(.*?)&", link).group(1)
            if "accounts.google.com" in full_url:
                continue  # skip junk links

            blog_res = requests.get(full_url, headers=headers, timeout=10)
            blog_soup = BeautifulSoup(blog_res.text, "html.parser")
            text = blog_soup.get_text(separator="\n")

            # Clean up whitespace
            text = re.sub(r"\n+", "\n", text)

            # Look for "Day X" patterns
            day_blocks = re.findall(r"(Day\s*\d+)[\:\-\s]*([\s\S]{20,200})", text, re.IGNORECASE)

            cleaned_itinerary = []
            for day_label, plan in day_blocks:
                line = f"{day_label.strip().title()}: {plan.strip().splitlines()[0]}"
                cleaned_itinerary.append(line)
                if len(cleaned_itinerary) == 5:
                    break

            if cleaned_itinerary:
                return cleaned_itinerary

        except Exception as e:
            continue

    return ["We couldn't find a clean day-by-day itinerary from blog sources."]
