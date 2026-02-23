# terminal/admin.py
from django.contrib import admin
from .models import FeedItem, PostMedia, Follow, Reaction, Save, Comment


@admin.register(FeedItem)
class FeedItemAdmin(admin.ModelAdmin):
    list_display = ("id", "type", "user", "title", "created_at")
    list_filter = ("type", "created_at")
    search_fields = ("title", "content", "user__email", "user__username")


@admin.register(PostMedia)
class PostMediaAdmin(admin.ModelAdmin):
    list_display = ("id", "feed_item", "order")
    list_filter = ("order",)
    search_fields = ("feed_item__title",)


@admin.register(Follow)
class FollowAdmin(admin.ModelAdmin):
    list_display = ("follower", "following", "created_at")
    search_fields = ("follower__email", "following__email")


@admin.register(Reaction)
class ReactionAdmin(admin.ModelAdmin):
    list_display = ("user", "feed_item", "kind", "created_at")
    list_filter = ("kind",)
    search_fields = ("user__email", "feed_item__title")


@admin.register(Save)
class SaveAdmin(admin.ModelAdmin):
    list_display = ("user", "feed_item", "created_at")
    search_fields = ("user__email", "feed_item__title")


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ("author", "feed_item", "created_at")
    search_fields = ("author__email", "text")
    list_filter = ("created_at",)