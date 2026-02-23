import requests
from bs4 import BeautifulSoup
import re

def scrape_blogs_for_city(city):
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/117.0.0.0 Safari/537.36"
    }

    search_query = f"best things to do in {city} site:travel.blog OR site:theculturetrip.com OR site:nomadicmatt.com"
    serp_url = "https://html.duckduckgo.com/html/"

    try:
        response = requests.post(serp_url, data={"q": search_query}, headers=headers, timeout=10)
        soup = BeautifulSoup(response.text, "html.parser")
        links = [a["href"] for a in soup.select("a.result__url") if "http" in a["href"]][:5]
    except Exception as e:
        print(f"Search scraping failed: {e}")
        return []

    blog_results = []

    for link in links:
        try:
            page = requests.get(link, headers=headers, timeout=10)
            page.raise_for_status()
            page_soup = BeautifulSoup(page.content, "html.parser")

            paragraphs = page_soup.find_all("p")
            for p in paragraphs:
                text = p.get_text().strip()
                if len(text.split()) > 6 and any(kw in text.lower() for kw in ["visit", "explore", "experience", "hidden", "top", "thing"]):
                    clean_text = re.sub(r"\s+", " ", text)
                    blog_results.append(clean_text)

        except Exception as e:
            print(f"Failed to scrape blog {link}: {e}")

    return blog_results[:20]
