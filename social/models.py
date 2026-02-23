# social/models.py
from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.core.validators import MaxLengthValidator
from django.db import models
from django.utils import timezone

User = settings.AUTH_USER_MODEL


class Timestamped(models.Model):
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Activity(Timestamped):
    """
    A generic 'actor did verb to target' row that powers feeds.
    Examples: ("alice", "reviewed", Review#123) or ("bob", "saved", Guide#9)
    """
    actor = models.ForeignKey(User, on_delete=models.CASCADE, related_name="activities")
    verb = models.CharField(max_length=64, db_index=True)

    target_ct = models.ForeignKey(ContentType, on_delete=models.CASCADE, null=True, blank=True)
    target_id = models.PositiveIntegerField(null=True, blank=True)
    target = GenericForeignKey("target_ct", "target_id")

    # Optional: who this activity is primarily "about"
    subject_ct = models.ForeignKey(
        ContentType,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="+",
    )
    subject_id = models.PositiveIntegerField(null=True, blank=True)
    subject = GenericForeignKey("subject_ct", "subject_id")

    extra = models.JSONField(default=dict, blank=True)
    privacy = models.CharField(
        max_length=16,
        choices=[("public", "Public"), ("followers", "Followers"), ("private", "Private")],
        default="public",
        db_index=True,
    )

    class Meta:
        indexes = [models.Index(fields=["actor", "created_at"])]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.actor} {self.verb} {self.target or ''}".strip()


class Notification(Timestamped):
    """
    A user-visible nudge, e.g., "Bob commented on your review".
    NOTE: related_name values are distinct from those in `reviews.Notification`
    to avoid reverse-accessor clashes.
    """
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="social_notifications",            # <— changed
    )
    actor = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sent_social_notifications",       # <— changed (optional but tidy)
    )

    verb = models.CharField(max_length=64)  # "commented", "followed", "liked", etc.
    message = models.CharField(max_length=240, blank=True, default="")

    target_ct = models.ForeignKey(ContentType, on_delete=models.CASCADE, null=True, blank=True)
    target_id = models.PositiveIntegerField(null=True, blank=True)
    target = GenericForeignKey("target_ct", "target_id")

    is_read = models.BooleanField(default=False, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Notify {self.user}: {self.verb}"


class Like(Timestamped):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="likes")
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField()
    content_object = GenericForeignKey("content_type", "object_id")

    class Meta:
        unique_together = [("user", "content_type", "object_id")]
        indexes = [models.Index(fields=["user", "content_type", "object_id"])]

    def __str__(self):
        return f"{self.user} ♥ {self.content_object}"


class Bookmark(Timestamped):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="bookmarks")
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField()
    content_object = GenericForeignKey("content_type", "object_id")

    class Meta:
        unique_together = [("user", "content_type", "object_id")]
        indexes = [models.Index(fields=["user", "content_type", "object_id"])]

    def __str__(self):
        return f"{self.user} ★ {self.content_object}"


class Mute(Timestamped):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="mutes")
    muted_user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="muted_by")

    class Meta:
        unique_together = [("user", "muted_user")]

    def __str__(self):
        return f"{self.user} muted {self.muted_user}"


class Block(Timestamped):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="blocks")
    blocked_user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="blocked_by")

    class Meta:
        unique_together = [("user", "blocked_user")]

    def __str__(self):
        return f"{self.user} blocked {self.blocked_user}"


class Report(Timestamped):
    STATUS_CHOICES = [
        ("open", "Open"),
        ("reviewing", "Reviewing"),
        ("closed", "Closed"),
    ]
    reporter = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reports")
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField()
    content_object = GenericForeignKey("content_type", "object_id")

    reason = models.CharField(max_length=64)
    notes = models.TextField(blank=True, validators=[MaxLengthValidator(2000)])
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default="open", db_index=True)

    class Meta:
        indexes = [models.Index(fields=["status", "created_at"])]

    def __str__(self):
        return f"Report by {self.reporter} on {self.content_object} ({self.status})"

# --- Messaging ---------------------------------------------------------------
from django.conf import settings
from django.db import models
from django.utils import timezone

User = settings.AUTH_USER_MODEL


class MessageThread(models.Model):
    """
    One conversation. 2+ users supported. Use participants relation to scope access.
    """
    subject = models.CharField(max_length=200, blank=True, default="")
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_message_at = models.DateTimeField(default=timezone.now, db_index=True)

    def __str__(self):
        return self.subject or f"Thread #{self.pk}"

    def touch(self, when=None):
        self.last_message_at = when or timezone.now()
        self.save(update_fields=["last_message_at", "updated_at"])


class ThreadParticipant(models.Model):
    """
    Per-user settings for a thread (soft delete, archive, read status, etc.)
    """
    thread = models.ForeignKey(MessageThread, on_delete=models.CASCADE, related_name="participants")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="message_participations")
    joined_at = models.DateTimeField(default=timezone.now)

    # mailbox-ish flags (per participant)
    is_archived = models.BooleanField(default=False, db_index=True)
    is_deleted = models.BooleanField(default=False, db_index=True)

    # read tracking
    last_read_at = models.DateTimeField(null=True, blank=True)
    unread_count = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = [("thread", "user")]
        indexes = [
            models.Index(fields=["user", "is_deleted", "is_archived"]),
            models.Index(fields=["thread", "user"]),
        ]

    def __str__(self):
        return f"{self.user} in {self.thread}"

    def mark_read(self, when=None):
        self.last_read_at = when or timezone.now()
        if self.unread_count:
            self.unread_count = 0
        self.save(update_fields=["last_read_at", "unread_count"])


class Message(models.Model):
    """
    A single message in a thread.
    """
    thread = models.ForeignKey(MessageThread, on_delete=models.CASCADE, related_name="messages")
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name="messages_authored")
    body = models.TextField()
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    # Optional: lightweight edits
    edited_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [models.Index(fields=["thread", "created_at"])]

    def __str__(self):
        return f"Msg #{self.pk} by {self.author}"

    def save(self, *args, **kwargs):
        new = self.pk is None
        super().save(*args, **kwargs)
        if new:
            # bump thread timestamp
            self.thread.touch(self.created_at)
            # increment recipients' unread counts
            for tp in self.thread.participants.exclude(user=self.author):
                if not tp.is_deleted:
                    tp.unread_count = (tp.unread_count or 0) + 1
                    tp.save(update_fields=["unread_count"])

            # create notifications for recipients (uses your social.Notification)
            try:
                from .models import Notification  # same app
                for tp in self.thread.participants.exclude(user=self.author):
                    Notification.objects.create(
                        user=tp.user,
                        actor=self.author,
                        verb="messaged",
                        message=(self.thread.subject or "New message"),
                        target=self.thread,  # generic FK supported by your Notification
                    )
            except Exception:
                # don't break message creation if notifications hiccup
                pass