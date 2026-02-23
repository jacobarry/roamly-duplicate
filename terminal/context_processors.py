# terminal/context_processors.py
from .services import fetch_feed

def global_feed_snippets(request):
    try:
        items = fetch_feed(limit=10)
    except Exception:
        items = []
    return {"global_recent_posts": items}