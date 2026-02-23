# guides/urls.py
from django.urls import path
from . import views

app_name = "guides"

urlpatterns = [
    # Public Guides landing (what navbar should use)
    path("", views.public_home, name="public_home"),

    # Stable alias for templates/nav (prevents NoReverseMatch on guides:landing)
    path("landing/", views.public_home, name="landing"),

    # Logged-in Guides dashboard
    # Canonical path: /guides/my/
    path("my/", views.guides_home, name="home"),

    # Backward-compatible alias: /guides/home/
    path("home/", views.guides_home, name="home_alias"),

    # Optional: About Guides page (keep ONE alias)
    path("about/", views.guides_landing, name="about"),

    # Questionnaire
    path("questionnaire/", views.questionnaire_view, name="questionnaire"),

    # View a specific city guide
    path("city/<str:city>/", views.city_guide, name="city_guide"),

    # Save/unsave a guide
    path("guide/<int:guide_id>/toggle-save/", views.toggle_save_guide, name="toggle_save_guide"),

    # PDF export / test
    path("city/<str:city>/export.pdf", views.export_guide_pdf, name="export_guide_pdf"),
    path("test-pdf/", views.test_pdf_view, name="test_pdf"),

    # Planner handoff
    path("planner/start/", views.trip_planner, name="guide_to_planner_latest"),
    path("planner/from/<int:guide_id>/", views.guide_to_planner, name="guide_to_planner"),

    # Backward-compatible alias (avoid hyphenated name going forward)
    path("planner/to/<int:guide_id>/", views.guide_to_planner, name="guide_to_planner_alias"),

    # Report issue with a guide (POST target)
    path("report-error/", views.report_error, name="report_error"),
]