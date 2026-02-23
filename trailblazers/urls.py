# trailblazers/urls.py
from django.urls import path
from . import views

app_name = "trailblazers"

urlpatterns = [
    # -------------------------------
    # Public directory + profile
    # -------------------------------
    # Root directory page (this name is used in your navbar)
    path("", views.public_trailblazers_home, name="public_trailblazers_home"),
    # Optional alias for older links:
    path("landing/", views.public_trailblazers_home, name="landing"),

    # Public Trailblazer profile (uses slug from TrailblazerProfile)
    path("<slug:slug>/", views.public_profile_view, name="public_trailblazer_profile"),

    # -------------------------------
    # Application & Dashboard (creator)
    # -------------------------------
    path("apply/", views.apply_to_be_trailblazer, name="apply_trailblazer"),
    path("dashboard/", views.trailblazer_dashboard, name="trailblazer_dashboard"),
    path("dashboard/edit-layout/", views.edit_profile_layout, name="edit_profile_layout"),
    path("dashboard/save-layout/", views.save_trailblazer_layout, name="save_trailblazer_layout"),
]

# -----------------------------------------
# Optional: Storefront routes (only if the corresponding views exist)
# This avoids import errors if you haven’t built these yet.
# -----------------------------------------
optional_patterns = []

if hasattr(views, "tb_dashboard"):
    optional_patterns.append(
        path("dashboard/storefront/", views.tb_dashboard, name="storefront_dashboard")
    )

if hasattr(views, "product_create"):
    optional_patterns.append(
        path("dashboard/storefront/products/new/", views.product_create, name="product_create")
    )

if hasattr(views, "product_toggle"):
    optional_patterns.append(
        path("dashboard/storefront/products/<int:pk>/toggle/", views.product_toggle, name="product_toggle")
    )

if hasattr(views, "service_create"):
    optional_patterns.append(
        path("dashboard/storefront/services/new/", views.service_create, name="service_create")
    )

if hasattr(views, "service_toggle"):
    optional_patterns.append(
        path("dashboard/storefront/services/<int:pk>/toggle/", views.service_toggle, name="service_toggle")
    )

# If you have a separate “public trailblazer page” view (different from public_profile_view):
if hasattr(views, "public_trailblazer_page"):
    optional_patterns.append(
        path("u/<slug:slug>/", views.public_trailblazer_page, name="public_trailblazer")
    )

urlpatterns += optional_patterns
