# places/models.py
from __future__ import annotations

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.text import slugify


class Place(models.Model):
    """
    Minimal place record keyed by (source, external_id), e.g. ("nominatim","N123456789").
    Stores a display_name plus handy faceting fields (city/state/country) and lat/lon.
    """

    SOURCE_NOMINATIM = "nominatim"
    SOURCE_PHOTON = "photon"
    SOURCE_CHOICES = [
        (SOURCE_NOMINATIM, "Nominatim"),
        (SOURCE_PHOTON, "Photon"),
    ]

    source = models.CharField(max_length=20, choices=SOURCE_CHOICES, default=SOURCE_NOMINATIM, db_index=True)
    external_id = models.CharField(max_length=64, db_index=True)
    osm_type = models.CharField(max_length=10, blank=True, default="")

    name = models.CharField(max_length=255)
    display_name = models.TextField()
    slug = models.SlugField(max_length=280, blank=True)

    lat = models.FloatField()
    lon = models.FloatField()

    city = models.CharField(max_length=120, blank=True, default="")
    state = models.CharField(max_length=120, blank=True, default="")
    country = models.CharField(max_length=120, blank=True, default="")
    country_code = models.CharField(max_length=8, blank=True, default="")

    category = models.CharField(max_length=120, blank=True, default="")
    subtype = models.CharField(max_length=120, blank=True, default="")

    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        unique_together = (("source", "external_id"),)
        indexes = [
            models.Index(fields=["source", "external_id"]),
            models.Index(fields=["country", "state", "city"]),
            models.Index(fields=["name"]),
            models.Index(fields=["slug"]),
        ]
        ordering = ["name"]

    def __str__(self) -> str:
        return self.display_name or self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            tail = f"-{self.external_id}" if self.external_id else ""
            base = f"{self.name}-{self.city or self.state or self.country or ''}{tail}"
            self.slug = slugify(base)[:280]
        return super().save(*args, **kwargs)

    @staticmethod
    def _first_nonempty(*vals):
        for v in vals:
            if v:
                return v
        return ""

    @classmethod
    def from_nominatim(cls, raw: dict) -> "Place":
        """
        Build/return Place from a single Nominatim 'search' or 'lookup' result.
        Uses a stable external_id format that matches autocomplete(): N/W/R + osm_id when available.
        """
        osm_id = raw.get("osm_id")
        osm_type = (raw.get("osm_type") or "").lower()  # node/way/relation

        if osm_id and osm_type:
            ext_id = f"{osm_type[0].upper()}{osm_id}"
        else:
            ext_id = str(raw.get("place_id") or osm_id or "")

        if not ext_id:
            raise ValueError("No external id in Nominatim payload")

        name = raw.get("name") or ""
        display_name = raw.get("display_name") or name

        lat = float(raw.get("lat"))
        lon = float(raw.get("lon"))

        addr = raw.get("address") or {}
        city = cls._first_nonempty(addr.get("city"), addr.get("town"), addr.get("village"), addr.get("hamlet"))
        state = addr.get("state") or ""
        country = addr.get("country") or ""
        country_code = (addr.get("country_code") or "").upper()

        classif = raw.get("class") or ""
        typ = raw.get("type") or ""

        obj, _ = cls.objects.get_or_create(
            source=cls.SOURCE_NOMINATIM,
            external_id=ext_id,
            defaults=dict(
                osm_type=osm_type,
                name=name or display_name,
                display_name=display_name,
                lat=lat,
                lon=lon,
                city=city,
                state=state,
                country=country,
                country_code=country_code,
                category=classif,
                subtype=typ,
            ),
        )
        return obj

    @classmethod
    def from_photon(cls, raw: dict) -> "Place":
        props = raw.get("properties") or {}
        geom = raw.get("geometry") or {}
        coords = (geom.get("coordinates") or [None, None])
        lon, lat = coords[0], coords[1]

        ext_id = str(props.get("osm_id") or props.get("osm_id_str") or "")
        if not ext_id:
            raise ValueError("No external id in Photon payload")

        name = props.get("name") or ""
        display_name = props.get("formatted") or name

        city = cls._first_nonempty(props.get("city"), props.get("county"), props.get("town"), props.get("village"))
        state = props.get("state") or ""
        country = props.get("country") or ""
        country_code = (props.get("countrycode") or "").upper()

        classif = props.get("osm_key") or ""
        typ = props.get("osm_value") or ""
        osm_type = (props.get("osm_type") or "").lower()

        obj, _ = cls.objects.get_or_create(
            source=cls.SOURCE_PHOTON,
            external_id=ext_id,
            defaults=dict(
                osm_type=osm_type,
                name=name or display_name,
                display_name=display_name,
                lat=float(lat),
                lon=float(lon),
                city=city,
                state=state,
                country=country,
                country_code=country_code,
                category=classif,
                subtype=typ,
            ),
        )
        return obj


# =============================================================================
# BUSINESS / PAID OVERLAY
# =============================================================================

def place_asset_upload_path(instance, filename: str) -> str:
    return f"places/{instance.place_id}/assets/{filename}"


class PlaceBusinessProfile(models.Model):
    class Tier(models.TextChoices):
        FREE = "free", "Free"
        CLAIMED = "claimed", "Claimed"
        SPONSORED = "sponsored", "Sponsored"

    place = models.OneToOneField(Place, on_delete=models.CASCADE, related_name="business")

    tier = models.CharField(max_length=16, choices=Tier.choices, default=Tier.FREE, db_index=True)

    is_verified = models.BooleanField(default=False, db_index=True)
    verified_at = models.DateTimeField(blank=True, null=True)

    display_title = models.CharField(max_length=255, blank=True, default="")
    short_description = models.CharField(max_length=220, blank=True, default="")
    long_description = models.TextField(blank=True, default="")

    website_url = models.URLField(blank=True, default="")
    booking_url = models.URLField(blank=True, default="")
    phone = models.CharField(max_length=40, blank=True, default="")
    email = models.EmailField(blank=True, default="")

    hero_image = models.ImageField(upload_to=place_asset_upload_path, blank=True, null=True)
    logo_image = models.ImageField(upload_to=place_asset_upload_path, blank=True, null=True)

    cta_text = models.CharField(max_length=40, blank=True, default="")
    cta_url = models.URLField(blank=True, default="")

    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="updated_place_business_profiles",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["tier", "is_verified"])]

    def __str__(self) -> str:
        return f"BusinessProfile({self.place_id})"

    def mark_verified(self, by_user=None):
        self.is_verified = True
        self.verified_at = timezone.now()
        if by_user:
            self.updated_by = by_user
        self.save(update_fields=["is_verified", "verified_at", "updated_by", "updated_at"])


# =============================================================================
# CLAIMING
# =============================================================================

class PlaceManager(models.Model):
    place = models.ForeignKey(Place, on_delete=models.CASCADE, related_name="managers")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="managed_places")
    role = models.CharField(max_length=40, blank=True, default="Manager")
    verified_at = models.DateTimeField(default=timezone.now)

    class Meta:
        unique_together = ("place", "user")
        indexes = [models.Index(fields=["place", "user"])]

    def __str__(self) -> str:
        return f"{self.user} manages {self.place}"


class PlaceClaimRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        NEEDS_INFO = "NEEDS_INFO", "Needs info"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    class Method(models.TextChoices):
        WEBSITE = "WEBSITE", "Website verification"
        DOCUMENT = "DOCUMENT", "Document upload"

    place = models.ForeignKey(Place, on_delete=models.CASCADE, related_name="claim_requests")
    requester = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="place_claim_requests")

    business_name = models.CharField(max_length=200, blank=True, default="")
    contact_email = models.EmailField(blank=True, default="")
    contact_phone = models.CharField(max_length=50, blank=True, default="")
    role = models.CharField(max_length=80, blank=True, default="")

    method = models.CharField(max_length=20, choices=Method.choices, default=Method.DOCUMENT)
    website_url = models.URLField(blank=True, default="")
    document = models.FileField(upload_to="places/claims/%Y/%m/%d/", blank=True, null=True)

    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)
    admin_note = models.TextField(blank=True, default="")

    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["place", "status", "created_at"]),
            models.Index(fields=["requester", "status", "created_at"]),
        ]
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Claim {self.place} by {self.requester} ({self.status})"

    def approve(self, by_user=None, verify: bool = True):
        bp, _ = PlaceBusinessProfile.objects.get_or_create(place=self.place)
        bp.tier = PlaceBusinessProfile.Tier.CLAIMED
        bp.updated_by = by_user
        if verify:
            bp.is_verified = True
            bp.verified_at = timezone.now()
        bp.save()

        PlaceManager.objects.get_or_create(
            place=self.place,
            user=self.requester,
            defaults={"role": self.role or "Manager", "verified_at": timezone.now()},
        )

        self.status = self.Status.APPROVED
        self.admin_note = self.admin_note or ""
        self.save(update_fields=["status", "admin_note", "updated_at"])

    def reject(self, by_user=None, note: str = ""):
        self.status = self.Status.REJECTED
        if note:
            self.admin_note = note
        self.save(update_fields=["status", "admin_note", "updated_at"])