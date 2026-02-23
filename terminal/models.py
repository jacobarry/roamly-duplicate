# terminal/models.py
from __future__ import annotations

from django.conf import settings
from django.db import models
from django.utils import timezone
from places.models import Place  # explicit import to avoid stray ('terminal','place') refs

User = settings.AUTH_USER_MODEL


# ==============================================================
# FEED ITEM = main Terminal post type
# ==============================================================

class FeedItem(models.Model):
    """
    A post in the Roamly 'terminal' feed.

    Types:
      - moment   : quick travel updates / highlights
      - trip     : trip reviews / summaries (can link to FullTripReview)
      - boost    : longer blog-style posts
      - question : "ask the hive mind"
      - tip      : short, actionable travel tips
    """
    TYPE_CHOICES = [
        ("moment", "Moment"),
        ("trip", "Trip Review"),
        ("boost", "Blog Post"),   # was "Boost"
        ("question", "Question"),
        ("tip", "Travel Tip"),
    ]

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="feed_items",
    )
    type = models.CharField(
        max_length=20,
        choices=TYPE_CHOICES,
        default="moment",
        blank=True,
        db_index=True,
    )

    # Main text
    title = models.CharField(max_length=200, blank=True)
    content = models.TextField(blank=True)

    # Optional numeric rating (mainly for trip-type posts)
    rating = models.PositiveSmallIntegerField(
        default=0,
        blank=True,
        help_text="1–5 stars for trip reviews; 0 = no rating",
    )

    # Optional single photo (legacy). The gallery lives in PostMedia below.
    photo = models.ImageField(
        upload_to="feed/photos/%Y/%m/%d/",
        blank=True,
        null=True,
    )

    # Composer helpers
    location_name = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )
    attached_url = models.URLField(
        blank=True,
        null=True,
    )

    # Cross-links
    review = models.ForeignKey(
        "reviews.Review",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="feed_items",
    )
    trip = models.ForeignKey(
        "reviews.FullTripReview",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="feed_items",
    )

    # Canonical place link (OSM/Nominatim integration)
    place = models.ForeignKey(
        Place,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="feed_items",
    )

    # Timestamps
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["type", "created_at"]),
            models.Index(fields=["user", "created_at"]),
        ]

    def __str__(self) -> str:
        base = self.title or ((self.content[:40] + "…") if self.content else "(no content)")
        try:
            who = getattr(self.user, "email", None) or str(self.user)
        except Exception:
            who = str(self.user)
        return f"{self.get_type_display()} by {who} — {base}"


# ==============================================================
# MEDIA GALLERY FOR POSTS
# ==============================================================

class PostMedia(models.Model):
    """
    An image attached to a FeedItem (inline upload from the composer).

    Template uses: post.media.all -> m.image.url / m.alt_text
    """
    feed_item = models.ForeignKey(
        FeedItem,
        on_delete=models.CASCADE,
        related_name="media",
    )
    image = models.ImageField(upload_to="terminal/post_media/%Y/%m/%d/")
    alt_text = models.CharField(max_length=200, blank=True, default="")
    order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order", "-created_at", "id"]

    def __str__(self) -> str:
        return f"Media #{self.pk} for FeedItem #{self.feed_item_id}"


# ==============================================================
# FOLLOWERS (user ←→ user)
# ==============================================================

class Follow(models.Model):
    follower = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="terminal_following_relations",
    )
    following = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="terminal_follower_relations",
    )
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        unique_together = ("follower", "following")
        indexes = [
            models.Index(fields=["follower", "created_at"]),
            models.Index(fields=["following", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.follower} → {self.following}"


# ==============================================================
# REACTIONS (LIKE / CHEER)
# ==============================================================

class Reaction(models.Model):
    class Kind(models.TextChoices):
        CHEER = "CHEER", "Cheers"

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="terminal_reactions",
    )
    feed_item = models.ForeignKey(
        FeedItem,
        on_delete=models.CASCADE,
        related_name="reactions",
    )
    kind = models.CharField(
        max_length=16,
        choices=Kind.choices,
        default=Kind.CHEER,
    )
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        unique_together = ("user", "feed_item", "kind")

    def __str__(self) -> str:
        return f"{self.user} {self.kind} #{self.feed_item_id}"


# ==============================================================
# SAVED POSTS
# ==============================================================

class Save(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="terminal_saves",
    )
    feed_item = models.ForeignKey(
        FeedItem,
        on_delete=models.CASCADE,
        related_name="saves",
    )
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        unique_together = ("user", "feed_item")

    def __str__(self) -> str:
        return f"Save {self.user} ↦ #{self.feed_item_id}"


# ==============================================================
# COMMENTS
# ==============================================================

class Comment(models.Model):
    feed_item = models.ForeignKey(
        FeedItem,
        on_delete=models.CASCADE,
        related_name="comments",
    )
    author = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="terminal_comments",
    )
    text = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"Comment #{self.pk} on FeedItem #{self.feed_item_id}"