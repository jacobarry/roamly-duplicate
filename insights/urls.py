# insights/urls.py
from django.urls import path
from . import views

app_name = "insights"

# Safe alias: if views.feed doesn't exist, use tip_list
def _feed_view(request, *args, **kwargs):
    view_fn = getattr(views, "feed", views.tip_list)
    return view_fn(request, *args, **kwargs)

urlpatterns = [
    # ✅ Compat alias expected by navbar_user.html
    path("", views.public_home, name="home"),
    # Keep your current name too
    path("", views.public_home, name="public_home"),

    # Feed (optional)
    path("feed/", _feed_view, name="feed"),

    # Tips list & detail
    path("tips/", views.tip_list, name="tip_list"),
    path("tips/<int:pk>/", views.tip_detail, name="tip_detail"),
    # Location filter (after int:pk to avoid collisions)
    path("tips/<slug:location>/", views.tip_list, name="tip_list_by_location"),

    # CRUD + voting
    path("tips/new/", views.tip_create, name="tip_create"),
    path("tips/<int:pk>/edit/", views.tip_edit, name="tip_edit"),
    path("tips/<int:pk>/delete/", views.tip_delete, name="tip_delete"),
    path("tips/<int:pk>/vote/", views.tip_vote, name="tip_vote"),
]