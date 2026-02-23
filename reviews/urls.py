# reviews/urls.py
from django.urls import path
from . import views

app_name = "reviews"

urlpatterns = [
    # Public listing
    path("", views.reviews_home, name="home"),

    # Place hub routes
    # New: canonical place hub by Place ID (preferred)
    path("place/<int:place_id>/", views.place_hub, name="place_hub"),
    # Legacy: name/city/category querystring version (kept for backward compatibility)
    path("place/", views.place_reviews, name="place_reviews"),

    # Search
    path("search/", views.search, name="search"),

    # Submit reviews
    path("submit/", views.submit_review, name="submit_review"),
    path("submit-full/", views.submit_full_review, name="submit_full_review"),

    # AJAX quick-review form in trip detail modal
    path("submit/<int:trip_id>/<slug:cat_slug>/", views.submit_review_for_trip, name="submit_review_for_trip"),

    # Full-trip detail
    path("trip/<int:trip_id>/", views.trip_detail, name="trip_detail"),

    # Voting (AJAX)
    path("<int:review_id>/upvote/", views.upvote_review, name="upvote_review"),
    path("<int:review_id>/downvote/", views.downvote_review, name="downvote_review"),

    # Edit & delete review
    path("<int:review_id>/edit/", views.edit_review, name="edit_review"),
    path("<int:review_id>/delete/", views.delete_review, name="delete_review"),

    # Category questions JSON
    path("category-questions/<int:category_id>/", views.get_category_questions, name="category_questions_by_id"),
    path("api/categories/<slug:slug>/questions/", views.category_questions, name="category_questions_by_slug"),

    # Single-review detail (keep LAST so it doesn’t swallow other routes)
    path("<int:review_id>/", views.review_detail, name="detail"),
]