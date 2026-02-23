# roamly_project/urls.py
from django.conf import settings
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path

from home import views as home_views
from home.views import waitlist_admin_dashboard


def healthcheck(_request):
    return JsonResponse({"status": "ok"})


def url_probe(_request):
    from django.urls import NoReverseMatch, reverse

    data = {}
    for name in ("home:waitlist_landing", "home:home"):
        try:
            data[name] = reverse(name)
        except NoReverseMatch as e:
            data[f"{name}_error"] = str(e)
    return JsonResponse(data)


urlpatterns = [
    # ─────────── Public root: send "/" to the real home page ───────────
    # This uses the same view currently served at /app/ (per your url list).
    path("", home_views.home_view, name="root_home"),

    # Keep waitlist page reachable (but no longer the root)
    path("waitlist/", home_views.waitlist_landing, name="waitlist_landing_public"),

    # ─────────── Staff waitlist dashboard (NOT under /admin) ───────────
    path(
        "waitlist/admin-dashboard/",
        waitlist_admin_dashboard,
        name="waitlist_admin_dashboard",
    ),

    # ─────────── Admin & system ───────────
    path("admin/", admin.site.urls),
    path("__health__", healthcheck, name="healthcheck"),
    path("__urls__", url_probe),

    # ─────────── App URLConfs ───────────
    # IMPORTANT: home.urls is now mounted under /app/ to avoid clobbering "/"
    path("app/", include(("home.urls", "home"), namespace="home")),

    path("users/", include(("users.urls", "users"), namespace="users")),
    path("accounts/", include(("accounts.urls", "accounts"), namespace="accounts")),
    path("reviews/", include(("reviews.urls", "reviews"), namespace="reviews")),
    path(
        "admin-dashboard/",
        include(("admin_dashboard.urls", "admin_dashboard"), namespace="admin_dashboard"),
    ),
    path("guides/", include(("guides.urls", "guides"), namespace="guides")),
    path("planner/", include(("planner.urls", "planner"), namespace="planner")),
    path("trailblazers/", include(("trailblazers.urls", "trailblazers"), namespace="trailblazers")),
    path("insights/", include(("insights.urls", "insights"), namespace="insights")),
    path("places/", include(("places.urls", "places"), namespace="places")),
    path("social/", include(("social.urls", "social"), namespace="social")),
    path("terminal/", include(("terminal.urls", "terminal"), namespace="terminal")),
]


if settings.DEBUG:
    from django.conf.urls.static import static

    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)

    media_url = getattr(settings, "MEDIA_URL", None)
    media_root = getattr(settings, "MEDIA_ROOT", None)
    if media_url and media_root:
        urlpatterns += static(media_url, document_root=media_root)