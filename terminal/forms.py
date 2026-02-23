# terminal/forms.py
from __future__ import annotations

from django import forms

from .models import FeedItem, Comment
from reviews.models import FullTripReview
from places.models import Place


class FeedItemForm(forms.ModelForm):
    """
    Composer form used in:
      - Feed inline composer
      - Dedicated compose page

    Images are handled in the view via request.FILES.getlist("photos")
    and saved into PostMedia.

    Handles:
      - type (hidden)
      - title, content, rating
      - trip (optional; user’s FullTripReview instances)
      - review (optional)
      - location_name, attached_url
      - place (hidden, set from autocomplete)
    """

    place = forms.ModelChoiceField(
        queryset=Place.objects.all(),
        required=False,
        widget=forms.HiddenInput(attrs={"id": "composer-place-id"}),
    )

    class Meta:
        model = FeedItem
        fields = [
            "type",
            "title",
            "content",
            "rating",
            "trip",
            "review",
            "location_name",
            "attached_url",
            "place",
        ]
        widgets = {
            "type": forms.HiddenInput(),  # id="id_type" by default

            "title": forms.TextInput(
                attrs={
                    "placeholder": "Optional title (e.g., “Sunset at Golden Gate”)",
                    "class": "w-full rounded-xl border border-slate-300 px-3 py-2",
                    "id": "composer-title",
                }
            ),
            "content": forms.Textarea(
                attrs={
                    "rows": 3,
                    "placeholder": "Share your experience…",
                    "class": "w-full rounded-xl border border-slate-300 px-3 py-2",
                    "maxlength": 2000,
                    "id": "composer-content",
                }
            ),
            # IMPORTANT: we hide this input in the template, but the JS needs the id.
            "rating": forms.NumberInput(
                attrs={
                    "min": 0,  # allow 0 = no rating
                    "max": 5,
                    "class": "w-24 rounded-lg border border-slate-300 px-2 py-1.5 text-sm",
                    "id": "composer-rating",
                }
            ),
            "trip": forms.Select(
                attrs={
                    "class": "w-full rounded-lg border border-slate-300 px-2 py-1.5 text-sm",
                    "id": "composer-trip",
                }
            ),
            "location_name": forms.TextInput(
                attrs={
                    "placeholder": "Where? (optional)",
                    "class": "w-full rounded-lg border border-slate-300 px-2 py-1.5 text-sm",
                    "id": "composer-location",
                }
            ),
            "attached_url": forms.URLInput(
                attrs={
                    "placeholder": "Optional link",
                    "class": "w-full rounded-xl border border-slate-300 px-3 py-2 text-sm",
                    "id": "composer-url",
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop("user", None)
        super().__init__(*args, **kwargs)

        # ---- Make sure the autocomplete JS can always find the hidden place input ----
        if "place" in self.fields:
            self.fields["place"].widget.attrs.setdefault("id", "composer-place-id")

        # Scope Trip choices to the current user’s trips
        if "trip" in self.fields:
            if user is not None and getattr(user, "is_authenticated", False):
                self.fields["trip"].queryset = (
                    FullTripReview.objects.filter(user=user).order_by("-created_at")
                )
            else:
                self.fields["trip"].queryset = FullTripReview.objects.none()
            self.fields["trip"].required = False

        # Optional fields
        for name in ("title", "review", "location_name", "attached_url", "place", "rating"):
            if name in self.fields:
                self.fields[name].required = False

        # ---- Force single post type (one general post) ----
        # Keep type hidden and default to "moment".
        if "type" in self.fields:
            self.fields["type"].required = False
            self.fields["type"].initial = "moment"
            self.fields["type"].choices = FeedItem.TYPE_CHOICES

    def clean(self):
        cleaned = super().clean()
        ptype = (cleaned.get("type") or "").strip().lower()
        content = (cleaned.get("content") or "").strip()
        title = (cleaned.get("title") or "").strip()

        # Ensure non-empty posts (for whichever types you keep enabled)
        if ptype in {"moment", "question", "tip", "trip", "boost"} and not (content or title):
            self.add_error("content", "Please add some text (or a title).")

        # Blog posts must have a title
        if ptype == "boost" and not title:
            self.add_error("title", "Blog posts need a short title.")

        # Trip reviews should be reasonably detailed
        MIN_TRIP_CHARS = 40
        if ptype == "trip" and len(content) < MIN_TRIP_CHARS:
            self.add_error(
                "content",
                f"Trip reviews should be at least {MIN_TRIP_CHARS} characters long "
                "so other travelers can get value from them.",
            )

        # Normalize rating to an int in [1,5] or 0 if empty/invalid
        rating = cleaned.get("rating")
        if rating in (None, ""):
            cleaned["rating"] = 0
        else:
            try:
                rating_int = int(rating)
            except (TypeError, ValueError):
                rating_int = 0
            if rating_int < 1 or rating_int > 5:
                rating_int = 0
            cleaned["rating"] = rating_int

        return cleaned


class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ["text"]
        widgets = {
            "text": forms.Textarea(
                attrs={
                    "rows": 2,
                    "class": "textarea w-full rounded-xl border border-slate-300 px-3 py-2",
                    "placeholder": "Add a comment…",
                }
            )
        }