# places/admin.py
from __future__ import annotations

from django.contrib import admin, messages
from django.utils import timezone

from .models import Place, PlaceBusinessProfile, PlaceManager, PlaceClaimRequest


@admin.register(Place)
class PlaceAdmin(admin.ModelAdmin):
    list_display = ("name", "city", "state", "country", "source", "external_id", "slug", "created_at")
    list_filter = ("source", "country", "state")
    search_fields = ("name", "display_name", "city", "state", "country", "slug", "external_id")
    readonly_fields = ("created_at",)
    ordering = ("name",)


@admin.register(PlaceBusinessProfile)
class PlaceBusinessProfileAdmin(admin.ModelAdmin):
    list_display = ("place", "tier", "is_verified", "verified_at", "updated_at")
    list_filter = ("tier", "is_verified")
    search_fields = ("place__name", "place__display_name", "display_title", "website_url", "email", "phone")
    readonly_fields = ("verified_at", "updated_at")
    autocomplete_fields = ("place", "updated_by")


@admin.register(PlaceManager)
class PlaceManagerAdmin(admin.ModelAdmin):
    list_display = ("place", "user", "role", "verified_at")
    list_filter = ("role",)
    search_fields = ("place__name", "user__email", "user__username")
    autocomplete_fields = ("place", "user")
    readonly_fields = ("verified_at",)


@admin.register(PlaceClaimRequest)
class PlaceClaimRequestAdmin(admin.ModelAdmin):
    """
    Admin UX:
      - Queue view: list + filters + bulk actions
      - Detail view: one-click workflow buttons (Approve+Verify / Approve / Needs info / Reject)
    """
    change_form_template = "admin/places/placeclaimrequest/change_form.html"

    list_display = (
        "place",
        "requester",
        "status",
        "method",
        "business_name",
        "contact_email",
        "created_at",
        "updated_at",
    )
    list_filter = ("status", "method", "created_at")
    date_hierarchy = "created_at"
    search_fields = (
        "place__name",
        "place__display_name",
        "place__slug",
        "requester__email",
        "business_name",
        "contact_email",
        "contact_phone",
        "website_url",
    )
    autocomplete_fields = ("place", "requester")
    ordering = ("-created_at",)

    readonly_fields = ("created_at", "updated_at")
    fieldsets = (
        ("Claim", {"fields": ("place", "requester", "status", "created_at", "updated_at")}),
        ("Business / Contact", {"fields": ("business_name", "role", "contact_email", "contact_phone")}),
        ("Verification", {"fields": ("method", "website_url", "document")}),
        ("Admin Notes", {"fields": ("admin_note",)}),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("place", "requester")

    # ---------- Bulk actions (queue) ----------
    @admin.action(description="Approve + Verify selected")
    def approve_verify(self, request, queryset):
        count = 0
        for obj in queryset:
            if obj.status in (PlaceClaimRequest.Status.APPROVED, PlaceClaimRequest.Status.REJECTED):
                continue
            obj.approve(by_user=request.user, verify=True)
            count += 1
        messages.success(request, f"Approved + verified {count} claim(s).")

    @admin.action(description="Approve (no verify) selected")
    def approve_no_verify(self, request, queryset):
        count = 0
        for obj in queryset:
            if obj.status in (PlaceClaimRequest.Status.APPROVED, PlaceClaimRequest.Status.REJECTED):
                continue
            obj.approve(by_user=request.user, verify=False)
            count += 1
        messages.success(request, f"Approved {count} claim(s).")

    @admin.action(description="Mark selected as Needs info")
    def mark_needs_info(self, request, queryset):
        updated = queryset.exclude(status=PlaceClaimRequest.Status.APPROVED).update(
            status=PlaceClaimRequest.Status.NEEDS_INFO,
            updated_at=timezone.now(),
        )
        messages.info(request, f"Marked {updated} claim(s) as Needs info.")

    @admin.action(description="Reject selected")
    def reject_selected(self, request, queryset):
        count = 0
        for obj in queryset:
            if obj.status == PlaceClaimRequest.Status.REJECTED:
                continue
            obj.reject(by_user=request.user, note=(obj.admin_note or "Rejected"))
            count += 1
        messages.warning(request, f"Rejected {count} claim(s).")

    actions = ("approve_verify", "approve_no_verify", "mark_needs_info", "reject_selected")

    # ---------- Single-object workflow buttons (detail page) ----------
    def response_change(self, request, obj):
        if "_approve_verify" in request.POST:
            obj.approve(by_user=request.user, verify=True)
            self.message_user(request, "Approved + verified. Manager access granted.", level=messages.SUCCESS)
            return super().response_change(request, obj)

        if "_approve" in request.POST:
            obj.approve(by_user=request.user, verify=False)
            self.message_user(request, "Approved (not verified). Manager access granted.", level=messages.SUCCESS)
            return super().response_change(request, obj)

        if "_needs_info" in request.POST:
            obj.status = PlaceClaimRequest.Status.NEEDS_INFO
            obj.save(update_fields=["status", "updated_at"])
            self.message_user(request, "Marked as Needs info.", level=messages.INFO)
            return super().response_change(request, obj)

        if "_reject" in request.POST:
            note = (obj.admin_note or "Rejected")
            obj.reject(by_user=request.user, note=note)
            self.message_user(request, "Rejected.", level=messages.WARNING)
            return super().response_change(request, obj)

        return super().response_change(request, obj)