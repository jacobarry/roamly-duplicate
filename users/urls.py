# users/urls.py
from django.urls import path, reverse_lazy
from django.contrib.auth import views as auth_views
from . import views

app_name = "users"

urlpatterns = [
    # --- Auth ---
    path("login/",   views.CustomLoginView.as_view(),  name="login"),
    path("sign-in/", views.CustomLoginView.as_view(),  name="sign_in"),
    path("logout/",  views.CustomLogoutView.as_view(), name="logout"),
    path("sign-up/", views.sign_up,                    name="sign_up"),

    # --- Profile completion & settings ---
    path("complete-profile/", views.complete_profile, name="complete_profile"),
    path("edit/profile/",     views.edit_profile_view, name="edit_profile"),
    path("edit/billing/",     views.edit_billing,      name="edit_billing"),
    path("edit/account/",     views.edit_account,      name="edit_account"),

    # --- Dashboards ---
    path("dashboard/",            views.dashboard_view,           name="user_dashboard"),
    path("dashboard/reviews/",    views.review_dashboard,         name="dashboard_reviews"),
    path("dashboard/guides/",     views.travel_guide_dashboard,   name="dashboard_guides"),
    path("dashboard/planner/",    views.travel_planner_dashboard, name="dashboard_planner"),

    # --- Notifications ---
    path("notifications/", views.notifications_view, name="notifications"),

    # --- Public profile (React viewer + social) ---
    path("p/<slug:slug>/",           views.public_profile_react,  name="public_profile"),
    path("p/<slug:slug>/legacy/",    views.public_profile_legacy, name="public_profile_legacy"),
    path("p/<slug:slug>/follow/",    views.follow_user_view,      name="follow_user"),
    path("p/<slug:slug>/unfollow/",  views.unfollow_user_view,    name="unfollow_user"),

    # --- Public profile editing ---
    path("profile/public/edit/",         views.edit_public_profile,   name="edit_public_profile"),
    path("profile/public/editor/",       views.public_profile_editor, name="public_profile_editor"),
    path("profile/public/editor/react/", views.public_profile_editor, name="edit_public_profile_react"),

    # --- Layout APIs (owner-only) ---
    path("api/dashboard/layout/",         views.dashboard_layout,        name="dashboard_layout"),
    path("api/dashboard/layout/update/",  views.update_dashboard_layout, name="update_dashboard_layout"),
    path("api/profile/layout/",           views.profile_layout,          name="profile_layout"),
    path("api/profile/layout/update/",    views.update_profile_layout,   name="update_profile_layout"),

    # --- Profile data feeds (owner-only) ---
    path("api/profile/data/",             views.profile_data,             name="profile_data"),
    path("api/profile/reviews/",          views.profile_reviews,          name="profile_reviews"),
    path("api/profile/trips/",            views.profile_trips,            name="profile_trips"),
    path("api/profile/trips/update/",     views.update_profile_trips,     name="update_profile_trips"),
    path("api/profile/saved-guides/",     views.profile_saved_guides,     name="profile_saved_guides"),
    path("api/profile/saved-guides/update/", views.update_saved_guides,   name="update_saved_guides"),
    path("api/profile/countries/",        views.profile_countries,        name="profile_countries"),
    path("api/profile/countries/update/", views.profile_countries_update, name="profile_countries_update"),

    # --- Generic owner-curated widget data ---
    path("api/profile/widgets-data/<str:key>/", views.profile_widget_data, name="profile_widget_data"),

    # --- Cover photo & position ---
    path("api/profile/cover/upload/",   views.upload_cover_photo,    name="upload_cover_photo"),
    path("api/profile/cover-position/", views.update_cover_position, name="update_cover_position"),

    path("edit/messaging/", views.edit_messaging_prefs, name="edit_messaging_prefs"),

    # --- Password reset ---
    path(
        "password-reset/",
        auth_views.PasswordResetView.as_view(
            template_name="users/password_reset_form.html",
            email_template_name="users/password_reset_email.txt",
            subject_template_name="users/password_reset_subject.txt",
            success_url=reverse_lazy("users:password_reset_done"),
        ),
        name="password_reset",
    ),
    path(
        "password-reset/done/",
        auth_views.PasswordResetDoneView.as_view(
            template_name="users/password_reset_done.html"
        ),
        name="password_reset_done",
    ),
    path(
        "reset/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="users/password_reset_confirm.html",
            success_url=reverse_lazy("users:password_reset_complete"),
        ),
        name="password_reset_confirm",
    ),
    path(
        "reset/done/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="users/password_reset_complete.html"
        ),
        name="password_reset_complete",
    ),
]