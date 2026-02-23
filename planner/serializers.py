# planner/serializers.py
from rest_framework import serializers
from .models import Suggestion, TripDayActivity


class SuggestionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Suggestion
        fields = [
            "id",
            "category",
            "title",
            "description",
            "lat",
            "lng",
            "source",
            # rich place fields used by hover card
            "place_id",
            "website",
            "photo_url",
            "address",
        ]


class EventSerializer(serializers.ModelSerializer):
    # Write via TripDayActivity.notes; read as title/description
    description = serializers.CharField(source="notes", required=False, allow_blank=True)
    title = serializers.CharField(source="notes", read_only=True)

    # Consistent time formatting for frontend ("HH:MM")
    start_time = serializers.TimeField(
        format="%H:%M", input_formats=["%H:%M", "%H:%M:%S"], required=False
    )
    end_time = serializers.TimeField(
        format="%H:%M", input_formats=["%H:%M", "%H:%M:%S"], required=False
    )

    # Flattened suggestion fields (null-safe)
    suggestion_title     = serializers.CharField(source="suggestion.title", read_only=True, allow_null=True, default=None)
    suggestion_category  = serializers.CharField(source="suggestion.category", read_only=True, allow_null=True, default=None)
    suggestion_lat       = serializers.FloatField(source="suggestion.lat", read_only=True, allow_null=True, default=None)
    suggestion_lng       = serializers.FloatField(source="suggestion.lng", read_only=True, allow_null=True, default=None)
    suggestion_website   = serializers.CharField(source="suggestion.website", read_only=True, allow_null=True, default=None)
    suggestion_photo_url = serializers.CharField(source="suggestion.photo_url", read_only=True, allow_null=True, default=None)
    suggestion_address   = serializers.CharField(source="suggestion.address", read_only=True, allow_null=True, default=None)
    suggestion_place_id  = serializers.CharField(source="suggestion.place_id", read_only=True, allow_null=True, default=None)

    class Meta:
        model = TripDayActivity
        fields = [
            "id",
            "date",
            "start_time",
            "end_time",
            "description",         # write -> notes
            "title",               # read-only, from notes
            "suggestion",          # FK id (not nested)
            # flattened suggestion fields (read-only)
            "suggestion_title",
            "suggestion_category",
            "suggestion_lat",
            "suggestion_lng",
            "suggestion_website",
            "suggestion_photo_url",
            "suggestion_address",
            "suggestion_place_id",
        ]
        read_only_fields = [
            "id",
            "title",
            "suggestion_title",
            "suggestion_category",
            "suggestion_lat",
            "suggestion_lng",
            "suggestion_website",
            "suggestion_photo_url",
            "suggestion_address",
            "suggestion_place_id",
        ]
