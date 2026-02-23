# reviews/models.py
from __future__ import annotations

import requests
from django.conf import settings
from django.db import models

# Optional Google Maps integration
try:
    import googlemaps
    GMAPS = googlemaps.Client(key=getattr(settings, "GOOGLE_MAPS_API_KEY", None))
except Exception:
    GMAPS = None


class Category(models.Model):
    """A type of thing being reviewed (hotel, restaurant, tour, cruise, etc.)."""
    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=100, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class CategoryQuestion(models.Model):
    """An extra, dynamic question attached to a Category."""
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="questions")
    question_text = models.CharField(max_length=255)
    placeholder = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        ordering = ["category", "id"]

    def __str__(self):
        return f"{self.category.name}: {self.question_text}"


class FullTripPhoto(models.Model):
    """An uploaded photo for a full-trip review."""
    image = models.ImageField(upload_to="trip_photos/")
    caption = models.CharField(max_length=255, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-uploaded_at"]

    def __str__(self):
        return self.caption or f"Photo {self.id}"


class FullTripReview(models.Model):
    """A detailed, overall review of an entire trip."""
    BUDGET_CHOICES = [
        ("budget", "Budget"),
        ("midrange", "Midrange"),
        ("luxury", "Luxury"),
    ]
    STYLE_CHOICES = [
        ("solo", "Solo"),
        ("couple", "Couple"),
        ("family", "Family"),
        ("group", "Group"),
    ]
    OVERALL_CHOICES = [(i, f"{i}/5") for i in range(1, 6)]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField(max_length=255, help_text="Short, catchy title for your trip")
    destination = models.CharField(max_length=255)
    start_date = models.DateField()
    end_date = models.DateField()
    time_of_year = models.CharField(max_length=50, help_text="e.g. Summer 2024, Christmas season")

    # Structured lists
    flights = models.TextField(blank=True, help_text="List flights (airline + flight #)")
    hotels = models.TextField(blank=True, help_text="List hotels (name + city)")
    restaurants = models.TextField(blank=True, help_text="List restaurants (name + location)")
    tours = models.TextField(blank=True, help_text="List tours or activities")

    # Ratings and narrative
    budget_level = models.CharField(max_length=20, choices=BUDGET_CHOICES)
    travel_style = models.CharField(max_length=20, choices=STYLE_CHOICES)
    overall_rating = models.PositiveSmallIntegerField(choices=OVERALL_CHOICES)
    highlights = models.TextField(help_text="What made this trip special?")
    pain_points = models.TextField(blank=True, help_text="What didn’t go so well?")
    tips = models.TextField(blank=True, help_text="Your top tips for future travelers")
    changes = models.TextField("What would you change?", blank=True)
    favorite_part = models.TextField("What was your favorite part?", blank=True)

    photos = models.ManyToManyField(FullTripPhoto, blank=True, help_text="Upload photos of your trip")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user.get_username()} – {self.title} ({self.destination})"


class Review(models.Model):
    """
    A single-place review (hotel, restaurant, tour, etc.),
    optionally tied to a FullTripReview and/or a canonical Place.
    """
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
    ]
    TRIP_WORTHINESS_CHOICES = [
        (5, "Essential Stop"),
        (4, "Hidden Gem"),
        (3, "Good, Not Great"),
        (2, "Just Okay"),
        (1, "Skip It"),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

    # Optional canonical place link (safe string reference avoids circular imports)
    place = models.ForeignKey(
        "places.Place",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reviews",
    )

    # If this Review belongs to a full-trip, link it here:
    full_trip = models.ForeignKey(
        FullTripReview,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="quick_reviews",
    )

    category = models.ForeignKey(Category, on_delete=models.CASCADE)

    # Optional lightweight title for search/UX
    title = models.CharField(max_length=255, blank=True)

    # The “place” as typed by the author (kept for display/search)
    place_name = models.CharField(max_length=255)
    city_state_country = models.CharField(max_length=255)
    visit_date = models.DateField(blank=True, null=True)

    price_range = models.CharField(max_length=3, blank=True, help_text="e.g. $, $$, $$$")
    recommend = models.BooleanField(default=False)
    pros = models.TextField(blank=True)
    cons = models.TextField(blank=True)
    post_anonymously = models.BooleanField(default=False)

    trip_worthiness = models.PositiveSmallIntegerField(
        choices=TRIP_WORTHINESS_CHOICES,
        default=3,
        help_text="How worthwhile was this place?",
    )

    # Main body of the review
    content = models.TextField()

    photo = models.ImageField(upload_to="review_photos/", blank=True, null=True)

    # Geocoding fields (so you can plot on a map)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)

    # Approval workflow:
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")

    # Vote counters
    upvotes = models.IntegerField(default=0)
    downvotes = models.IntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        """Attempt geocoding on `city_state_country` if latitude/longitude missing."""
        if (self.latitude is None or self.longitude is None) and self.city_state_country:
            # Try Google Maps first
            if GMAPS:
                try:
                    results = GMAPS.geocode(self.city_state_country)
                    if results:
                        loc = results[0]["geometry"]["location"]
                        self.latitude = loc.get("lat")
                        self.longitude = loc.get("lng")
                except Exception:
                    pass

            # Fallback to OpenStreetMap/Nominatim
            if self.latitude is None or self.longitude is None:
                try:
                    resp = requests.get(
                        "https://nominatim.openstreetmap.org/search",
                        params={"q": self.city_state_country, "format": "json", "limit": 1},
                        headers={"User-Agent": "RoamlyApp"},
                        timeout=5,
                    )
                    data = resp.json()
                    if data:
                        self.latitude = float(data[0]["lat"])
                        self.longitude = float(data[0]["lon"])
                except Exception:
                    pass

        super().save(*args, **kwargs)

    def __str__(self):
        label = self.title or self.place_name
        return f"{self.user.get_username()} – {label} ({self.category.name})"

    # Back-compat helper for any code that referenced .body
    @property
    def body(self) -> str:
        return self.content


class ReviewAnswer(models.Model):
    """A user’s answer to one of the dynamic CategoryQuestion prompts."""
    review = models.ForeignKey(Review, on_delete=models.CASCADE, related_name="answers")
    question = models.ForeignKey(CategoryQuestion, on_delete=models.CASCADE)
    answer_text = models.TextField()

    class Meta:
        ordering = ["review", "question"]

    def __str__(self):
        return f"Answer to '{self.question.question_text}'"


class ReviewVote(models.Model):
    """An upvote or downvote on a Review by a specific user."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    review = models.ForeignKey(Review, on_delete=models.CASCADE)
    is_upvote = models.BooleanField()

    class Meta:
        unique_together = ("user", "review")

    def __str__(self):
        verb = "Upvote" if self.is_upvote else "Downvote"
        return f"{self.user.get_username()} – {verb} on review {self.review.id}"


class ReviewComment(models.Model):
    """A comment on a single Review."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    review = models.ForeignKey(Review, on_delete=models.CASCADE, related_name="comments")
    content = models.TextField(max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.user.get_username()} – comment on review {self.review.id}"


class Notification(models.Model):
    """
    Simple in-app notification for review comments.
    When a user comments on someone’s review, create one of these for the author.
    """
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications_sent",
    )
    review = models.ForeignKey(Review, on_delete=models.CASCADE, related_name="notifications")
    comment = models.ForeignKey(ReviewComment, on_delete=models.CASCADE, related_name="notifications")
    unread = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Notify {self.recipient.username}: “{self.actor.username} commented on Review #{self.review.id}”"