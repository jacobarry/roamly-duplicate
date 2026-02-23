# reviews/admin.py

from django.contrib import admin
from .models import (
    Category,
    CategoryQuestion,
    FullTripPhoto,
    FullTripReview,
    Review,
    ReviewAnswer,
)

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name",)
    ordering = ("name",)

@admin.register(CategoryQuestion)
class CategoryQuestionAdmin(admin.ModelAdmin):
    """Your model only has question_text (and maybe placeholder)."""
    list_display = ("category", "question_text", "placeholder")
    list_filter  = ("category",)
    search_fields = ("question_text", "placeholder")
    ordering = ("category__name", "id")
    autocomplete_fields = ("category",)
    fields = ("category", "question_text", "placeholder")

class ReviewAnswerInline(admin.TabularInline):
    model = ReviewAnswer
    extra = 0
    fields = ("question", "answer_text")
    readonly_fields = ("question",)
    ordering = ("question__id",)

@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("user", "place_name", "city_state_country", "category", "trip_worthiness", "created_at")
    list_filter = ("category", "trip_worthiness", "created_at")
    search_fields = ("place_name", "city_state_country", "content", "user__email")
    readonly_fields = ("created_at",)
    fields = (
        "user",
        "category",
        "place_name",
        "city_state_country",
        "trip_worthiness",
        "content",
        "photo",
        "created_at",
    )
    ordering = ("-created_at",)
    inlines = (ReviewAnswerInline,)

@admin.register(ReviewAnswer)
class ReviewAnswerAdmin(admin.ModelAdmin):
    list_display = ("review", "question", "answer_text")
    search_fields = ("answer_text", "question__question_text")
    list_filter = ("question__category",)

@admin.register(FullTripPhoto)
class FullTripPhotoAdmin(admin.ModelAdmin):
    list_display = ("caption", "uploaded_at")
    readonly_fields = ("uploaded_at",)
    search_fields = ("caption",)
    ordering = ("-uploaded_at",)

@admin.register(FullTripReview)
class FullTripReviewAdmin(admin.ModelAdmin):
    list_display = ("user", "title", "destination", "start_date", "end_date", "budget_level", "travel_style", "overall_rating", "created_at")
    list_filter = ("budget_level", "travel_style", "overall_rating", "start_date", "created_at")
    search_fields = ("title", "destination", "user__email")
    readonly_fields = ("created_at",)
    fieldsets = (
        (None, {"fields": ("user", "title", "destination", "start_date", "end_date", "time_of_year")}),
        ("Itinerary Items", {"fields": ("flights", "hotels", "restaurants", "tours")}),
        ("Ratings & Narrative", {"fields": ("budget_level", "travel_style", "overall_rating", "highlights", "pain_points", "tips", "changes", "favorite_part")}),
        ("Photos & Meta", {"fields": ("photos", "created_at")}),
    )
    ordering = ("-created_at",)