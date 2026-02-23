# home/admin.py

import csv
from django.contrib import admin
from django.http import HttpResponse

from .models import ContactMessage, WaitlistUser


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ("created_at", "name", "email", "subject")
    readonly_fields = ("created_at",)
    ordering = ("-created_at",)


@admin.register(WaitlistUser)
class WaitlistUserAdmin(admin.ModelAdmin):
    list_display = ("email", "first_name", "source", "how_did_you_hear", "created_at")
    search_fields = ("email", "first_name", "how_did_you_hear", "source")
    list_filter = ("source", "created_at")
    date_hierarchy = "created_at"
    ordering = ("-created_at",)
    actions = ["export_as_csv"]

    def export_as_csv(self, request, queryset):
        """
        Admin action to export selected waitlist users as CSV.
        """
        field_names = ["email", "first_name", "how_did_you_hear", "source", "created_at"]

        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = "attachment; filename=waitlist_users.csv"

        writer = csv.writer(response)
        writer.writerow(field_names)

        for obj in queryset:
            row = [getattr(obj, field) for field in field_names]
            writer.writerow(row)

        return response

    export_as_csv.short_description = "Export selected waitlist users as CSV"


# Optional: make the admin UI look nicer
admin.site.site_header = "Roamly Admin"
admin.site.index_title = "Roamly Administration"
admin.site.site_title = "Roamly Admin"