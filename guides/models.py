# guides/models.py

from datetime import date, timedelta

from django.conf import settings
from django.db import models

from .utils import extract_daily_itinerary


class TravelGuide(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE
    )
    city = models.CharField(max_length=100)
    season = models.CharField(max_length=20)
    content = models.TextField()
    raw_text = models.TextField(
        blank=True,
        null=True,
        help_text="The raw Markdown output from the AI, used to seed the planner."
    )
    created_at = models.DateTimeField(auto_now_add=True)
    regenerated = models.BooleanField(default=False)
    pdf_downloads = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = ('user', 'city', 'season')

    def __str__(self):
        return f"{self.city.title()} ({self.season}) – {self.user.email}"

    def get_day_slots(self):
        """
        Seed a simple day-by-day timeline from this guide’s raw_text (or content).
        Returns a list of slots, each with a date and a single 09:00 event whose
        description is the “plan” text for that day.
        """
        entries = extract_daily_itinerary(self.raw_text or self.content)
        slots = []
        today = date.today()
        for idx, entry in enumerate(entries):
            slot_date = today + timedelta(days=idx)
            slots.append({
                "date": slot_date,
                "events": [
                    {
                        "id": f"{self.pk}-{idx}",
                        "start_time": "09:00",
                        "description": entry["plan"],
                        "lat": None,
                        "lng": None,
                    }
                ],
            })
        return slots


class GuideComment(models.Model):
    guide = models.ForeignKey(
        TravelGuide,
        on_delete=models.CASCADE,
        related_name='comments'
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE
    )
    text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.email} on {self.guide.city}"


class SavedGuide(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE
    )
    guide = models.ForeignKey(
        TravelGuide,
        on_delete=models.CASCADE
    )
    saved_at = models.DateTimeField(auto_now_add=True)
    saved = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.user.email} saved {self.guide.city}"
