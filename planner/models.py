# planner/models.py

from __future__ import annotations

from uuid import uuid4

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import CheckConstraint, F, Q


CATEGORY_CHOICES = [
    ("city",        "City"),
    ("hotel",       "Hotels"),
    ("restaurant",  "Restaurants"),
    ("tour",        "Tours"),
    ("activity",    "Activities"),
    ("hidden_gem",  "Hidden Gems"),
    ("travel",      "Transfer/Travel"),
]

BUDGET_CHOICES = [
    ("$",   "$"),
    ("$$",  "$$"),
    ("$$$", "$$$"),
]


class Trip(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField(max_length=200, blank=True)
    destination = models.CharField(max_length=200)
    start_date = models.DateField()
    end_date = models.DateField()
    budget = models.CharField(max_length=5, choices=BUDGET_CHOICES, default="$$")
    cover_photo = models.ImageField(upload_to="trip_covers/", blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            CheckConstraint(
                name="trip_dates_valid",
                check=Q(end_date__gte=F("start_date")),
            ),
        ]

    def __str__(self) -> str:
        return self.title or self.destination


class Suggestion(models.Model):
    trip = models.ForeignKey(Trip, related_name="suggestions", on_delete=models.CASCADE)

    # NEW: canonical link to your Places app
    # (safe: doesn't collide with google_place_id)
    place = models.ForeignKey(
        "places.Place",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="planner_suggestions",
    )

    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    lat = models.FloatField(null=True, blank=True)
    lng = models.FloatField(null=True, blank=True)
    source = models.CharField(max_length=20)  # e.g. "guide", "places", "review"

    # Rich place fields (used by hover card + official links)
    # RENAMED to avoid FK collision: was `place_id`
    google_place_id = models.CharField(max_length=128, blank=True)
    website = models.URLField(blank=True)
    photo_url = models.URLField(blank=True)
    address = models.CharField(max_length=255, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["trip", "category"]),
            models.Index(fields=["trip", "title"]),
            models.Index(fields=["place"]),
        ]
        ordering = ["category", "title", "id"]

    def __str__(self) -> str:
        return f"{self.title} ({self.get_category_display()})"

    @property
    def is_specific(self) -> bool:
        """Whether we have enough place data for travel times / rich card."""
        return bool(
            self.google_place_id
            or self.website
            or self.photo_url
            or (self.lat is not None and self.lng is not None)
            or self.place_id  # FK exists
        )


class TripDayActivity(models.Model):
    trip = models.ForeignKey(Trip, related_name="events", on_delete=models.CASCADE)
    suggestion = models.ForeignKey(Suggestion, null=True, blank=True, on_delete=models.SET_NULL)
    date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    notes = models.TextField(blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["trip", "date"]),
        ]
        ordering = ["date", "start_time", "id"]
        constraints = [
            CheckConstraint(
                name="event_time_order",
                check=Q(end_time__gt=F("start_time")),
            ),
        ]

    def __str__(self) -> str:
        return f"{self.trip} — {self.date} {self.start_time}-{self.end_time}"

    @property
    def title(self) -> str:
        """Friendly alias used by serializers/UI; mirrors 'notes'."""
        return self.notes or ""

    def clean(self):
        # Ensure times make sense
        if self.start_time and self.end_time and self.end_time <= self.start_time:
            raise ValidationError({"end_time": "End time must be after start time."})

        # Ensure event date falls within the trip window
        if self.trip_id and self.date:
            if self.date < self.trip.start_date or self.date > self.trip.end_date:
                raise ValidationError({"date": "Event date must be within the trip's start/end dates."})

    def save(self, *args, **kwargs):
        # Run model validation on normal saves (bulk_create skips this, which is fine for seeding)
        self.full_clean()
        return super().save(*args, **kwargs)


class TripShare(models.Model):
    trip = models.ForeignKey(Trip, on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    role = models.CharField(max_length=4, choices=[("view", "View"), ("edit", "Edit")])
    token = models.UUIDField(default=uuid4, unique=True)

    def __str__(self) -> str:
        return f"{self.trip} shared with {self.user} ({self.role})"