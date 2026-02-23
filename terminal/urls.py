# terminal/urls.py
from django.urls import path

from . import views

app_name = "terminal"

urlpatterns = [
    path("", views.feed, name="feed"),
    path("compose/", views.compose, name="compose"),

    path("p/<int:post_id>/", views.post_detail, name="post_detail"),
    path("p/<int:post_id>/edit/", views.post_edit, name="post_edit"),
    path("p/<int:post_id>/delete/", views.post_delete, name="post_delete"),

    path("p/<int:post_id>/like/", views.like_toggle, name="like_toggle"),
    path("p/<int:post_id>/save/", views.save_toggle, name="save_toggle"),

    path("p/<int:post_id>/like/ajax/", views.like_ajax, name="like_ajax"),
    path("p/<int:post_id>/save/ajax/", views.save_ajax, name="save_ajax"),

    path("p/<int:post_id>/comment/", views.comment, name="comment"),
    path("u/<slug:public_slug>/follow/", views.follow_toggle, name="follow_toggle"),

    # ✅ NEW: media management
    path("media/<int:media_id>/delete/", views.post_media_delete, name="post_media_delete"),
    path("p/<int:post_id>/media/reorder/", views.post_media_reorder, name="post_media_reorder"),
]