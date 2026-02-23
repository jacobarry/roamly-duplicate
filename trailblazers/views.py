# trailblazers/views.py

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import get_user_model
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from .models import (
    TrailblazerProfile,
    TrailblazerApplication,
    TrailblazerEarning,
)
from reviews.models import Review
import json

User = get_user_model()

# -------- Helpers -------------------------------------------------------------

def _profile_qs_for_user(user):
    """Return a queryset for the current user's profile whether FK is `owner` or `user`."""
    if hasattr(TrailblazerProfile, "owner"):
        return TrailblazerProfile.objects.filter(owner=user)
    return TrailblazerProfile.objects.filter(user=user)

def _profile_filter_public(qs=None):
    """Apply the correct public visibility filter (is_enabled vs is_active)."""
    qs = qs or TrailblazerProfile.objects.all()
    if hasattr(TrailblazerProfile, "is_enabled"):
        return qs.filter(is_enabled=True)
    if hasattr(TrailblazerProfile, "is_active"):
        return qs.filter(is_active=True)
    return qs

def _profile_owner_user(profile):
    """Resolve the user who owns the profile (supports either `owner` or `user`)."""
    return getattr(profile, "owner", getattr(profile, "user", None))

# -------------------------------
# Trailblazer Application
# -------------------------------
@login_required
def apply_to_be_trailblazer(request):
    if request.method == "POST":
        TrailblazerApplication.objects.get_or_create(user=request.user)
        return redirect("trailblazer_dashboard")
    return render(request, "trailblazers/apply.html")

# -------------------------------
# Dashboard (Private)
# -------------------------------
@login_required
def trailblazer_dashboard(request):
    profile = _profile_qs_for_user(request.user).first()
    application = TrailblazerApplication.objects.filter(user=request.user).first()
    slug = request.user.email.split("@")[0] if getattr(request.user, "email", None) else "user"
    return render(request, "trailblazers/dashboard.html", {
        "profile": profile,
        "application": application,
        "username": slug,
    })

# -------------------------------
# Layout Editor Page
# -------------------------------
@login_required
def edit_profile_layout(request):
    profile = _profile_qs_for_user(request.user).first()
    if profile is None:
        if hasattr(TrailblazerProfile, "owner"):
            profile = TrailblazerProfile.objects.create(owner=request.user)
        else:
            profile = TrailblazerProfile.objects.create(user=request.user)
    layout_blocks = profile.layout_config or []
    return render(request, "trailblazers/edit_layout.html", {
        "profile": profile,
        "layout_blocks": layout_blocks,
    })

# -------------------------------
# Save Layout (AJAX Endpoint)
# -------------------------------
@login_required
@csrf_exempt
def save_trailblazer_layout(request):
    if request.method == "POST":
        if hasattr(TrailblazerProfile, "owner"):
            profile = get_object_or_404(TrailblazerProfile, owner=request.user)
        else:
            profile = get_object_or_404(TrailblazerProfile, user=request.user)
        try:
            data = json.loads(request.body)
            profile.layout_config = data.get("layout", [])
            profile.save()
            return JsonResponse({"status": "success"})
        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid JSON"}, status=400)
    return JsonResponse({"error": "Invalid request method"}, status=405)

# -------------------------------
# Trailblazer Directory (Public)
# -------------------------------
def trailblazer_directory_view(request):
    trailblazers = _profile_filter_public(TrailblazerProfile.objects.all()).order_by("-created_at")
    return render(request, "trailblazers/directory.html", {"trailblazers": trailblazers})

# -------------------------------
# Public Trailblazer Profile (via slug)
# -------------------------------
def public_profile_view(request, slug):
    qs = _profile_filter_public(TrailblazerProfile.objects.all())
    profile = get_object_or_404(qs, slug=slug)
    layout_blocks = profile.layout_config or []
    owner_user = _profile_owner_user(profile)
    reviews = Review.objects.filter(user=owner_user, status="approved")[:5] if owner_user else Review.objects.none()
    return render(request, "trailblazers/profile.html", {
        "profile": profile,
        "layout_blocks": layout_blocks,
        "reviews": reviews,
    })

# -------------------------------
# Public Trailblazers Home (landing)
# -------------------------------
import logging
logger = logging.getLogger(__name__)

def public_trailblazers_home(request):
    try:
        from django.apps import apps
        Profile = apps.get_model("trailblazers", "TrailblazerProfile")

        qs = Profile.objects.all()

        # Public visibility: prefer is_enabled, or fall back to is_active if present.
        if hasattr(Profile, "is_enabled"):
            qs = qs.filter(is_enabled=True)
        elif hasattr(Profile, "is_active"):
            qs = qs.filter(is_active=True)

        # Pull owner if that FK exists.
        try:
            if any(f.name == "owner" for f in Profile._meta.get_fields()):
                qs = qs.select_related("owner")
        except Exception:
            pass

        # Order by created_at if present.
        if any(f.name == "created_at" for f in Profile._meta.get_fields()):
            qs = qs.order_by("-created_at")

        trailblazers = list(qs[:8])

        return render(request, "trailblazers/public_home.html", {
            "trailblazers": trailblazers
        })

    except Exception:
        # This guarantees we’ll see the stacktrace in logs.
        logger.exception("public_trailblazers_home failed")
        # Render a minimal page so users don’t see a 500 while we debug.
        return render(request, "trailblazers/public_home.html", {
            "trailblazers": []
        }, status=200)