# home/views.py
import random
from datetime import timedelta

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.db.models.functions import TruncDate
from django.shortcuts import render, redirect
from django.utils import timezone

from reviews.models import Review
from users.models import Profile
from .forms import ContactForm, WaitlistSignupForm
from .models import WaitlistUser


# ───────────────────────────────────────────────────────────
# Public / Marketing Views
# ───────────────────────────────────────────────────────────

def home_view(request):
    """
    Primary marketing / product homepage (hero, featured reviews, etc.).

    Currently mapped to /app/ (see home/urls.py) so that the root (/)
    can serve the waitlist landing page for early-access.
    """
    hero_images = ["hero1.jpg", "hero2.jpg", "hero3.jpg"]
    selected_image = random.choice(hero_images)

    featured_reviews = Review.objects.order_by("-created_at")[:12]

    return render(
        request,
        "home/home.html",
        {
            "hero_image": selected_image,
            "featured_reviews": featured_reviews,
        },
    )


def about_roamly(request):
    return render(request, "home/about_roamly.html")


def business_landing(request):
    return render(request, "home/business.html")


@login_required
def user_profile(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    reviews = Review.objects.filter(user=request.user).order_by("-created_at")[:6]
    return render(
        request,
        "home/profile.html",
        {
            "profile": profile,
            "reviews": reviews,
        },
    )


def contact_view(request):
    if request.method == "POST":
        # Honeypot field to catch bots
        if request.POST.get("hp"):
            messages.success(request, "Thanks! We'll contact you soon.")
            return redirect("home:contact")

        form = ContactForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Thanks! We'll contact you soon.")
            return redirect("home:contact")
    else:
        form = ContactForm()

    return render(request, "home/contact.html", {"form": form})


def privacy_policy(request):
    return render(request, "home/privacy.html")


def terms_conditions(request):
    return render(request, "home/terms.html")


def faqs(request):
    return render(request, "home/faqs.html")


def neutrality_ads(request):
    return render(request, "home/neutrality_ads.html")


# ───────────────────────────────────────────────────────────
# Waitlist Views
# ───────────────────────────────────────────────────────────

def waitlist_landing(request):
    """
    Public waitlist landing page.
    This is mapped to the root URL (/) through home/urls.py.
    """
    if request.method == "POST":
        form = WaitlistSignupForm(request.POST)
        if form.is_valid():
            WaitlistUser.objects.get_or_create(
                email=form.cleaned_data["email"],
                defaults={
                    "first_name": form.cleaned_data.get("first_name", ""),
                    "how_did_you_hear": form.cleaned_data.get("how_did_you_hear", ""),
                    "source": "landing",
                },
            )
            return redirect("home:waitlist_thanks")
    else:
        form = WaitlistSignupForm()

    return render(request, "home/waitlist_landing.html", {"form": form})


def waitlist_thanks(request):
    return render(request, "home/waitlist_thanks.html")


# ───────────────────────────────────────────────────────────
# Staff Analytics Dashboard for Waitlist
# ───────────────────────────────────────────────────────────

@staff_member_required
def waitlist_admin_dashboard(request):
    """
    Simple analytics dashboard for WaitlistUser.
    Visible only to logged-in staff via /admin/waitlist-dashboard/.
    """
    now = timezone.now()
    last_7 = now - timedelta(days=7)
    last_30 = now - timedelta(days=30)

    total_signups = WaitlistUser.objects.count()
    last_7_signups = WaitlistUser.objects.filter(created_at__gte=last_7).count()
    last_30_signups = WaitlistUser.objects.filter(created_at__gte=last_30).count()

    # Signups per day (last 30 days)
    daily_qs = (
        WaitlistUser.objects.filter(created_at__gte=last_30)
        .annotate(day=TruncDate("created_at"))
        .values("day")
        .annotate(count=Count("id"))
        .order_by("day")
    )
    daily_labels = [row["day"].strftime("%Y-%m-%d") for row in daily_qs]
    daily_counts = [row["count"] for row in daily_qs]

    # Signups by source
    source_qs = (
        WaitlistUser.objects.values("source")
        .annotate(count=Count("id"))
        .order_by("-count")
    )
    source_labels = [row["source"] or "unknown" for row in source_qs]
    source_counts = [row["count"] for row in source_qs]

    context = {
        "total_signups": total_signups,
        "last_7_signups": last_7_signups,
        "last_30_signups": last_30_signups,
        "daily_labels": daily_labels,
        "daily_counts": daily_counts,
        "source_labels": source_labels,
        "source_counts": source_counts,
    }
    return render(request, "home/waitlist_admin_dashboard.html", context)