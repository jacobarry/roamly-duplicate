# trailblazers/admin.py
from typing import Optional

from django.contrib import admin
from django.utils import timezone

from .models import (
    TrailblazerApplication,
    TrailblazerProfile,
    TrailblazerProgress,
    TrailblazerEarning,
    TBProduct,
    TBService,
)


# ---------- Small helpers ----------

def _fmt_dollars(cents: Optional[int]) -> str:
    cents = cents or 0
    return f"${cents/100:,.2f}"


# ---------- Trailblazer Profile ----------

@admin.register(TrailblazerProfile)
class TrailblazerProfileAdmin(admin.ModelAdmin):
    list_display = (
        "owner_email",
        "unlocked_at",
        "is_enabled",
        "products_count",
        "services_count",
    )
    list_filter = ("is_enabled",)
    search_fields = ("owner__email", "owner__username")
    readonly_fields = ("unlocked_at",)

    @admin.display(description="Owner Email")
    def owner_email(self, obj):
        return getattr(obj.owner, "email", "") or getattr(obj.owner, "username", "")

    @admin.display(description="Products")
    def products_count(self, obj):
        # TBProduct has FK: owner -> User
        return obj.owner.tb_products.count()

    @admin.display(description="Services")
    def services_count(self, obj):
        # TBService has FK: owner -> User
        return obj.owner.tb_services.count()


# ---------- Trailblazer Application ----------

@admin.register(TrailblazerApplication)
class TrailblazerApplicationAdmin(admin.ModelAdmin):
    list_display = ("user_email", "status", "submitted_at", "reviewed_at")
    list_filter = ("status",)
    search_fields = ("user__email", "user__username")
    actions = ("approve_selected", "reject_selected")

    @admin.display(description="User Email")
    def user_email(self, obj):
        return getattr(obj.user, "email", "") or getattr(obj.user, "username", "")

    @admin.action(description="Approve selected applications")
    def approve_selected(self, request, queryset):
        count = 0
        for app in queryset:
            app.status = "approved"
            app.reviewed_at = timezone.now()
            app.save(update_fields=["status", "reviewed_at"])
            # Ensure a TrailblazerProfile exists + unlocked timestamp
            tb, _ = TrailblazerProfile.objects.get_or_create(owner=app.user)
            if not tb.unlocked_at:
                tb.unlocked_at = timezone.now()
                tb.save(update_fields=["unlocked_at"])
            count += 1
        self.message_user(request, f"Approved {count} application(s).")

    @admin.action(description="Reject selected applications")
    def reject_selected(self, request, queryset):
        count = queryset.update(status="rejected", reviewed_at=timezone.now())
        self.message_user(request, f"Rejected {count} application(s).")


# ---------- Eligibility / Progress ----------

@admin.register(TrailblazerProgress)
class TrailblazerProgressAdmin(admin.ModelAdmin):
    list_display = ("user_email", "approved_reviews", "total_upvotes", "eligible")
    list_filter = ("eligible",)
    search_fields = ("user__email", "user__username")
    actions = ("recalculate_eligibility",)

    @admin.display(description="User Email")
    def user_email(self, obj):
        return getattr(obj.user, "email", "") or getattr(obj.user, "username", "")

    @admin.action(description="Recalculate eligibility for selected")
    def recalculate_eligibility(self, request, queryset):
        for prog in queryset:
            prog.check_eligibility()
        self.message_user(request, "Eligibility recalculated.")


# ---------- Earnings ----------

@admin.register(TrailblazerEarning)
class TrailblazerEarningAdmin(admin.ModelAdmin):
    list_display = ("user_email", "amount", "source", "created_at")
    list_filter = ("source",)
    search_fields = ("user__email", "user__username")

    @admin.display(description="User Email")
    def user_email(self, obj):
        return getattr(obj.user, "email", "") or getattr(obj.user, "username", "")


# ---------- Products ----------

@admin.register(TBProduct)
class TBProductAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "owner_email",
        "price_display",
        "currency",
        "is_active",
        "created_at",
    )
    list_filter = ("is_active", "currency")
    search_fields = ("title", "owner__email", "owner__username")
    prepopulated_fields = {"slug": ("title",)}

    @admin.display(description="Owner Email")
    def owner_email(self, obj):
        return getattr(obj.owner, "email", "") or getattr(obj.owner, "username", "")

    @admin.display(description="Price")
    def price_display(self, obj):
        return _fmt_dollars(obj.price_cents)


# ---------- Services ----------

@admin.register(TBService)
class TBServiceAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "owner_email",
        "price_display",
        "currency",
        "duration_minutes",
        "is_active",
        "created_at",
    )
    list_filter = ("is_active", "currency")
    search_fields = ("title", "owner__email", "owner__username")
    prepopulated_fields = {"slug": ("title",)}

    @admin.display(description="Owner Email")
    def owner_email(self, obj):
        return getattr(obj.owner, "email", "") or getattr(obj.owner, "username", "")

    @admin.display(description="Price")
    def price_display(self, obj):
        return _fmt_dollars(obj.price_cents)