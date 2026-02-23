from rest_framework import serializers

class PublicProfileSerializer(serializers.Serializer):
    first_name = serializers.CharField(source="user.first_name", required=False)
    last_name  = serializers.CharField(source="user.last_name", required=False)
    display_name = serializers.CharField(required=False, allow_blank=True)
    tagline = serializers.CharField(required=False, allow_blank=True)
    hometown = serializers.CharField(required=False, allow_blank=True)
    favorite_location = serializers.CharField(required=False, allow_blank=True)

    coverPositionX = serializers.IntegerField(source="cover_position_x", required=False)
    coverPositionY = serializers.IntegerField(source="cover_position_y", required=False)

    avatarUrl = serializers.SerializerMethodField()
    coverPhotoUrl = serializers.SerializerMethodField()
    badges = serializers.SerializerMethodField()

    def _abs(self, url: str) -> str:
        req = self.context.get("request")
        return req.build_absolute_uri(url) if req and url and url.startswith("/") else url

    def get_avatarUrl(self, obj):
        f = getattr(obj, "avatar", None) or getattr(obj, "profile_picture", None)
        url = getattr(f, "url", None) if f else None
        return self._abs(url) if url else None

    def get_coverPhotoUrl(self, obj):
        f = getattr(obj, "cover", None) or getattr(obj, "cover_photo", None) or getattr(obj, "banner", None)
        url = getattr(f, "url", None) if f else None
        return self._abs(url) if url else None

    def get_badges(self, obj):
        # Adapt to your model shape; return simple strings
        if hasattr(obj, "badges"):
            qs = getattr(obj.badges, "all", lambda: [])()
            return [getattr(b, "name", str(b)) for b in qs]
        return []