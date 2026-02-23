# trailblazers/views.py
"""
Trailblazers views:
- Public landing page
- Creator dashboard (gated by Trailblazer unlock)
- Create/Toggle products & services
- Public Trailblazer page (reuses users/public_profile.html with storefront context)
"""

from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render

from users.models import Profile  # for public profile reuse
from .models import TrailblazerProfile, TBProduct, TBService


# ---------------------------------------------------------------------
# Public landing
# ---------------------------------------------------------------------

def landing(request):
    """
    Public marketing / info page for Trailblazers.
    Template: trailblazers/landing.html
    """
    return render(request, "trailblazers/landing.html")


# ---------------------------------------------------------------------
# Dashboard (creator)
# ---------------------------------------------------------------------

@login_required
def tb_dashboard(request):
    """
    Creator dashboard for unlocked Trailblazers.
    Shows products/services and links to create forms.
    Template: trailblazers/dashboard.html
    """
    tb = getattr(request.user, "trailblazer", None)
    if not tb or not tb.unlocked_at:
        messages.info(request, "Trailblazer unlocks after 100 approved reviews.")
        return redirect("users:dashboard_reviews")

    products = TBProduct.objects.filter(owner=request.user)
    services = TBService.objects.filter(owner=request.user)

    return render(
        request,
        "trailblazers/dashboard.html",
        {"tb": tb, "products": products, "services": services},
    )


# ---------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------

def _price_to_cents(raw: str) -> int:
    """
    Convert a price string like "12.99" or "$12.99" to integer cents.
    Returns 0 on parse errors.
    """
    if not raw:
        return 0
    raw = raw.strip().replace("$", "").replace(",", "")
    try:
        return int((Decimal(raw) * 100).quantize(0))
    except (InvalidOperation, ValueError):
        return 0


# ---------------------------------------------------------------------
# Products
# ---------------------------------------------------------------------

@login_required
def product_create(request):
    """
    Create a product for the Trailblazer storefront.
    Template (GET): trailblazers/product_form.html
    POST expects: title, short_desc, long_desc, price, currency, external_url, tags
    Files: image, digital_file (optional)
    """
    tb = getattr(request.user, "trailblazer", None)
    if not tb or not tb.unlocked_at:
        return HttpResponseForbidden("Trailblazer not unlocked.")

    if request.method == "POST":
        title = (request.POST.get("title") or "").strip()
        if not title:
            messages.error(request, "Please provide a product title.")
            return redirect("trailblazers:product_create")

        prod = TBProduct.objects.create(
            owner=request.user,
            title=title,
            short_desc=(request.POST.get("short_desc") or "")[:180],
            long_desc=request.POST.get("long_desc") or "",
            price_cents=_price_to_cents(request.POST.get("price", "0")),
            currency=(request.POST.get("currency") or "USD").upper(),
            external_url=request.POST.get("external_url") or "",
            image=request.FILES.get("image"),
            digital_file=request.FILES.get("digital_file"),
            tags=[t.strip() for t in (request.POST.get("tags") or "").split(",") if t.strip()],
        )
        messages.success(request, f"Product “{prod.title}” created.")
        return redirect("trailblazers:dashboard")

    return render(request, "trailblazers/product_form.html")


@login_required
def product_toggle(request, pk: int):
    """
    Enable/disable a product.
    """
    prod = get_object_or_404(TBProduct, pk=pk, owner=request.user)
    prod.is_active = not prod.is_active
    prod.save(update_fields=["is_active"])
    state = "enabled" if prod.is_active else "disabled"
    messages.success(request, f"Product “{prod.title}” {state}.")
    return redirect("trailblazers:dashboard")


# ---------------------------------------------------------------------
# Services
# ---------------------------------------------------------------------

@login_required
def service_create(request):
    """
    Create a service for the Trailblazer storefront.
    Template (GET): trailblazers/service_form.html
    POST expects: title, description, price, currency, duration, booking_url
    """
    tb = getattr(request.user, "trailblazer", None)
    if not tb or not tb.unlocked_at:
        return HttpResponseForbidden("Trailblazer not unlocked.")

    if request.method == "POST":
        title = (request.POST.get("title") or "").strip()
        if not title:
            messages.error(request, "Please provide a service title.")
            return redirect("trailblazers:service_create")

        duration = request.POST.get("duration") or request.POST.get("duration_minutes") or "60"
        try:
            duration_minutes = max(1, int(duration))
        except ValueError:
            duration_minutes = 60

        svc = TBService.objects.create(
            owner=request.user,
            title=title,
            description=request.POST.get("description") or "",
            price_cents=_price_to_cents(request.POST.get("price", "0")),
            currency=(request.POST.get("currency") or "USD").upper(),
            duration_minutes=duration_minutes,
            booking_url=request.POST.get("booking_url") or "",
        )
        messages.success(request, f"Service “{svc.title}” created.")
        return redirect("trailblazers:dashboard")

    return render(request, "trailblazers/service_form.html")


@login_required
def service_toggle(request, pk: int):
    """
    Enable/disable a service.
    """
    svc = get_object_or_404(TBService, pk=pk, owner=request.user)
    svc.is_active = not svc.is_active
    svc.save(update_fields=["is_active"])
    state = "enabled" if svc.is_active else "disabled"
    messages.success(request, f"Service “{svc.title}” {state}.")
    return redirect("trailblazers:dashboard")


# ---------------------------------------------------------------------
# Public Trailblazer page
# ---------------------------------------------------------------------

def public_trailblazer_page(request, slug: str):
    """
    Public page at /trailblazers/u/<slug>/ that **reuses** the standard public profile
    template but injects Trailblazer storefront context so you aren’t maintaining two UIs.
    """
    profile = get_object_or_404(Profile, public_slug=slug)
    tb = getattr(profile.user, "trailblazer", None)

    # If not unlocked or disabled → fall back to normal public profile
    if not tb or not tb.unlocked_at or not tb.is_enabled:
        return redirect("users:public_profile", slug=slug)

    products = TBProduct.objects.filter(owner=profile.user, is_active=True)
    services = TBService.objects.filter(owner=profile.user, is_active=True)

    # Reuse your existing users/public_profile.html, with extra TB context
    return render(
        request,
        "users/public_profile.html",
        {
            "profile": profile,
            # Minimal fields your template already expects (can be filled later):
            "reviews": [],
            "stats": {"review_count": 0, "avg_worthiness": 0},
            "saved_guides": [],
            "saved_plans": [],
            # Trailblazer extras:
            "tb": tb,
            "tb_products": products,
            "tb_services": services,
            "is_trailblazer_page": True,
        },
    )