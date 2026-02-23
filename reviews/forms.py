# reviews/forms.py

from __future__ import annotations

from django import forms
from django.forms.widgets import HiddenInput, TextInput, Textarea, DateInput, ClearableFileInput
from django.forms.models import inlineformset_factory

from places.models import Place

from .models import (
    Category,
    CategoryQuestion,
    Review,
    ReviewAnswer,
    FullTripReview,
    FullTripPhoto,
    ReviewComment,
)

# ───────────────────────────────────────────────────────────────────────────────
# Widgets / helpers
# ───────────────────────────────────────────────────────────────────────────────

class MultiFileInput(ClearableFileInput):
    """A file-input widget that allows multiple file uploads."""
    allow_multiple_selected = True


# ───────────────────────────────────────────────────────────────────────────────
# Individual (quick) Review
# ───────────────────────────────────────────────────────────────────────────────

class ReviewForm(forms.ModelForm):
    """
    Quick review for a single place (hotel/restaurant/tour/cruise).
    NOTE: We do *not* inject question_* fields here to avoid duplication with the JS UI.
    """
    DESIRED_SINGULAR = ["hotel", "restaurant", "tour", "cruise"]
    DESIRED_PLURAL   = ["hotels", "restaurants", "tours", "cruises"]

    # Narrowed later in __init__ so hidden ID validates
    category = forms.ModelChoiceField(
        queryset=Category.objects.all(),
        widget=HiddenInput(),
    )

    # Used by the standalone form and the modal quick form;
    # inline formset will still set the FK on the instance.
    full_trip = forms.IntegerField(widget=HiddenInput(), required=False)

    trip_worthiness = forms.ChoiceField(
        choices=Review.TRIP_WORTHINESS_CHOICES,
        widget=HiddenInput(),
    )

    # Single photo on the quick review
    photo = forms.ImageField(required=False)

    # Hidden Place ID set by the autocomplete JS
    place = forms.ModelChoiceField(
        queryset=Place.objects.all(),
        required=False,
        widget=forms.HiddenInput(attrs={"id": "review-place-id"}),
    )

    class Meta:
        model = Review
        fields = [
            "category",
            "full_trip",
            "title",
            "place_name",
            "city_state_country",
            "visit_date",
            "price_range",
            "recommend",
            "pros",
            "cons",
            "post_anonymously",
            "trip_worthiness",
            "content",
            "photo",
            "place",
        ]
        widgets = {
            "title": TextInput(
                attrs={
                    "class": "w-full p-2 border border-gray-300 rounded-md",
                    "placeholder": "Optional title (e.g., “Perfect date night spot”)",
                }
            ),
            "place_name": TextInput(
                attrs={
                    "class": "w-full p-2 border border-gray-300 rounded-md",
                    "placeholder": "Name of hotel, restaurant, tour…",
                }
            ),
            "city_state_country": TextInput(
                attrs={
                    "class": "w-full p-2 border border-gray-300 rounded-md",
                    "placeholder": "City, State, Country (e.g. Paris, France)",
                }
            ),
            "visit_date": DateInput(
                attrs={
                    "type": "date",
                    "class": "w-full p-2 border border-gray-300 rounded-md",
                }
            ),
            "content": Textarea(
                attrs={
                    "class": "w-full p-2 border border-gray-300 rounded-md",
                    "rows": 4,
                    "placeholder": "Describe your experience…",
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        """
        Make the hidden 'category' field validate correctly by narrowing the queryset
        to the 4 canonical categories if available, else fall back to all categories.
        """
        super().__init__(*args, **kwargs)

        # Which of the canonical slugs exist?
        all_slugs = set(Category.objects.values_list("slug", flat=True))
        if set(self.DESIRED_SINGULAR).issubset(all_slugs):
            chosen_slugs = self.DESIRED_SINGULAR
        elif set(self.DESIRED_PLURAL).issubset(all_slugs):
            chosen_slugs = self.DESIRED_PLURAL
        else:
            chosen_slugs = None

        # Build ordered list used for the UI and for validation
        ordered_cats = []
        if chosen_slugs:
            pairs = [
                (["hotel"], ["hotels"]),
                (["restaurant"], ["restaurants"]),
                (["tour"], ["tours"]),
                (["cruise"], ["cruises"]),
            ]
            for singular_list, plural_list in pairs:
                inst = Category.objects.filter(slug__in=singular_list).first()
                if not inst:
                    inst = Category.objects.filter(slug__in=plural_list).first()
                if inst:
                    ordered_cats.append(inst)
        else:
            ordered_cats = list(Category.objects.all().order_by("name"))

        # Expose for the template’s category cards
        self.allowed_categories = ordered_cats

        # CRITICAL: Narrow queryset so the hidden ID validates
        if ordered_cats:
            self.fields["category"].queryset = Category.objects.filter(
                pk__in=[c.pk for c in ordered_cats]
            )
        else:
            self.fields["category"].queryset = Category.objects.all()


# ───────────────────────────────────────────────────────────────────────────────
# Full-trip Review (unchanged except the multi-file widget)
# ───────────────────────────────────────────────────────────────────────────────

class FullTripReviewForm(forms.ModelForm):
    """Detailed full-trip review (kept as you had it working)."""
    photos = forms.FileField(
        widget=MultiFileInput(attrs={"multiple": True}),
        required=False,
        help_text="You can upload up to 10 photos.",
    )

    class Meta:
        model = FullTripReview
        fields = [
            "title",
            "destination",
            "start_date",
            "end_date",
            "time_of_year",
            "flights",
            "hotels",
            "restaurants",
            "tours",
            "budget_level",
            "travel_style",
            "overall_rating",
            "highlights",
            "pain_points",
            "tips",
            "changes",
            "favorite_part",
        ]
        widgets = {
            "start_date": DateInput(attrs={"type": "date", "class": "w-full p-2 border border-gray-300 rounded-md"}),
            "end_date": DateInput(attrs={"type": "date", "class": "w-full p-2 border border-gray-300 rounded-md"}),
            "time_of_year": TextInput(attrs={"class": "w-full p-2 border border-gray-300 rounded-md", "placeholder": "e.g. Summer 2024"}),
            "flights": Textarea(attrs={"rows": 2, "class": "w-full p-2 border border-gray-300 rounded-md", "placeholder": "Airline + flight #"}),
            "hotels": Textarea(attrs={"rows": 2, "class": "w-full p-2 border border-gray-300 rounded-md", "placeholder": "Hotel name + city"}),
            "restaurants": Textarea(attrs={"rows": 2, "class": "w-full p-2 border border-gray-300 rounded-md", "placeholder": "Restaurant name + location"}),
            "tours": Textarea(attrs={"rows": 2, "class": "w-full p-2 border border-gray-300 rounded-md", "placeholder": "Tour or activity details"}),
            "highlights": Textarea(attrs={"rows": 3, "class": "w-full p-2 border border-gray-300 rounded-md", "placeholder": "What made this trip special?"}),
            "pain_points": Textarea(attrs={"rows": 3, "class": "w-full p-2 border border-gray-300 rounded-md", "placeholder": "What didn’t go so well?"}),
            "tips": Textarea(attrs={"rows": 3, "class": "w-full p-2 border border-gray-300 rounded-md", "placeholder": "Your top tips for future travelers"}),
            "changes": Textarea(attrs={"rows": 3, "class": "w-full p-2 border border-gray-300 rounded-md", "placeholder": "What would you change?"}),
            "favorite_part": Textarea(attrs={"rows": 3, "class": "w-full p-2 border border-gray-300 rounded-md", "placeholder": "What was your favorite part?"}),
        }

    def clean_photos(self):
        files = self.files.getlist("photos")
        if len(files) > 10:
            raise forms.ValidationError("You can upload up to 10 photos.")
        return files

    def save(self, commit=True):
        trip = super().save(commit=False)
        if commit:
            trip.save()
            # Attach uploaded photos
            for f in self.cleaned_data.get("photos", []):
                photo = FullTripPhoto.objects.create(image=f)
                trip.photos.add(photo)
        return trip


# Inline formset (unchanged)
ReviewFormSet = inlineformset_factory(
    FullTripReview,
    Review,
    form=ReviewForm,
    extra=1,
    can_delete=False,
    fk_name="full_trip",
)


# ───────────────────────────────────────────────────────────────────────────────
# Comments
# ───────────────────────────────────────────────────────────────────────────────

class ReviewCommentForm(forms.ModelForm):
    content = forms.CharField(
        label="Add a Comment",
        widget=Textarea(
            attrs={
                "class": "w-full p-2 border border-gray-300 rounded-md",
                "rows": 3,
                "placeholder": "Write your comment here…",
            }
        ),
        max_length=1000,
        help_text="Keep your comment constructive and respectful.",
    )

    class Meta:
        model = ReviewComment
        fields = ["content"]