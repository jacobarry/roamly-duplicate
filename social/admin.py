# social/admin.py
from django.contrib import admin
from django.apps import apps
from .models import (
    Activity, Notification, Like, Bookmark, Mute, Block, Report,
    MessageThread, ThreadParticipant, Message,
)

# --- Safe Unregister (prevents AlreadyRegistered errors) ---
for model in [Activity, Notification, Like, Bookmark, Mute, Block, Report,
              MessageThread, ThreadParticipant, Message]:
    try:
        admin.site.unregister(model)
    except admin.sites.NotRegistered:
        pass


# --- Messaging models ---
@admin.register(MessageThread)
class MessageThreadAdmin(admin.ModelAdmin):
    list_display = ("id", "subject", "last_message_at", "created_at")
    search_fields = ("subject",)
    ordering = ("-last_message_at",)


@admin.register(ThreadParticipant)
class ThreadParticipantAdmin(admin.ModelAdmin):
    list_display = (
        "id", "thread", "user", "is_archived", "is_deleted",
        "unread_count", "last_read_at",
    )
    list_filter = ("is_archived", "is_deleted")
    search_fields = ("user__email", "user__username", "thread__subject")


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("id", "thread", "author", "created_at")
    search_fields = ("author__email", "author__username", "thread__subject", "body")
    ordering = ("-created_at",)


# --- Core social models ---
@admin.register(Activity)
class ActivityAdmin(admin.ModelAdmin):
    list_display = ("id", "actor", "verb", "target", "privacy", "created_at")
    list_filter = ("verb", "privacy")
    search_fields = ("actor__email", "actor__username", "verb")
    date_hierarchy = "created_at"


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "actor", "verb", "message", "is_read", "created_at")
    list_filter = ("verb", "is_read")
    search_fields = ("user__email", "user__username", "message")
    date_hierarchy = "created_at"


@admin.register(Like)
class LikeAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "content_type", "object_id", "created_at")
    search_fields = ("user__email",)
    date_hierarchy = "created_at"


@admin.register(Bookmark)
class BookmarkAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "content_type", "object_id", "created_at")
    search_fields = ("user__email",)
    date_hierarchy = "created_at"


@admin.register(Mute)
class MuteAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "muted_user", "created_at")
    search_fields = ("user__email", "muted_user__email")
    date_hierarchy = "created_at"


@admin.register(Block)
class BlockAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "blocked_user", "created_at")
    search_fields = ("user__email", "blocked_user__email")
    date_hierarchy = "created_at"


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ("id", "reporter", "reason", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("reporter__email", "reason", "notes")
    date_hierarchy = "created_at"