# planner/urls.py
from django.urls import path
from . import views

app_name = "planner"

urlpatterns = [
    # --- Public landing (no login required) ---
    path("about/", views.planner_landing, name="landing"),

    # --- Authenticated pages ---
    path("", views.planner_home, name="planner_home"),

    path("start/", views.start_trip, name="start-trip"),          # kebab
    path("start/", views.start_trip, name="start_trip"),          # snake alias

    path("<int:trip_id>/", views.trip_planner, name="trip-planner"),
    path("<int:trip_id>/", views.trip_planner, name="trip_planner"),  # alias

    path("<int:trip_id>/delete/", views.delete_trip, name="delete_trip"),

    # --- API ---
    path("api/trips/<int:trip_id>/suggestions/", views.SuggestionListCreateView.as_view(), name="api-trip-suggestions"),
    path("api/trips/<int:trip_id>/events/",      views.EventListCreateView.as_view(),      name="api-trip-events"),
    path("api/trips/<int:trip_id>/events/<int:pk>/", views.EventDetailView.as_view(),      name="api-trip-event-detail"),
    path("api/trips/<int:trip_id>/travel-times/",     views.TravelTimesView.as_view(),     name="api-trip-travel-times"),

    # --- CSV export ---
    path("<int:trip_id>/export-csv/", views.export_planner_csv, name="planner_export_csv"),
]
