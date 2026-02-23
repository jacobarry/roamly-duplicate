# users/models.py

from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.db.models.signals import post_save
from django.utils import timezone
from django.utils.text import slugify
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.dispatch import receiver


# ---------------------------------------------------------------------
# Custom user
# ---------------------------------------------------------------------

class CustomUserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        """Create and return a regular user."""
        if not email:
            raise ValueError("Email address is required")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        """Create and return a superuser."""
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self.create_user(email, password, **extra_fields)


class CustomUser(AbstractBaseUser, PermissionsMixin):
    email       = models.EmailField(unique=True)
    is_active   = models.BooleanField(default=True)
    is_staff    = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)

    USERNAME_FIELD  = "email"
    REQUIRED_FIELDS = []

    objects = CustomUserManager()

    class Meta:
        ordering = ["-date_joined"]

    def __str__(self):
        return self.email

    @property
    def name(self):
        prof = getattr(self, "profile", None)
        if not prof:
            return self.email
        return prof.display_name or f"{prof.first_name} {prof.last_name}".strip() or self.email


# ---------------------------------------------------------------------
# Profile
# ---------------------------------------------------------------------

SUBSCRIPTION_CHOICES = (
    ("free", "Free (with ads)"),
    ("ad_free", "Ad-Free"),
)

# (Kept for reference—actual selected types are stored in a JSON list)
TRAVEL_TYPE_CHOICES = [
    ("couple", "Couple"),
    ("family", "Family"),
    ("beach", "Beach"),
    ("cruise", "Cruise"),
    ("mountains", "Mountains"),
    ("adventure", "Adventure"),
    ("luxury", "Luxury"),
    ("budget", "Budget"),
    ("roadtrip", "Road Trip"),
    ("city", "City Explorer"),
    ("nature", "Nature"),
    ("cultural", "Cultural"),
]


def avatar_upload_path(instance, filename):
    return f"profiles/{instance.user_id}/avatar/{filename}"


def cover_upload_path(instance, filename):
    return f"profiles/{instance.user_id}/cover/{filename}"


class Profile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

    # Public Info
    first_name   = models.CharField(max_length=100, blank=True)
    last_name    = models.CharField(max_length=100, blank=True)
    display_name = models.CharField(max_length=80, blank=True)
    tagline      = models.CharField(max_length=140, blank=True)
    public_slug  = models.SlugField(unique=True, blank=True, null=True, help_text="Public profile URL slug")

    # Profile Data
    hometown          = models.CharField(max_length=255, blank=True)
    bio               = models.TextField(blank=True)
    favorite_location = models.CharField(max_length=255, blank=True)
    bucket_list_trip  = models.CharField(max_length=255, blank=True)

    profile_picture   = models.ImageField(upload_to=avatar_upload_path, blank=True, null=True)
    cover_photo       = models.ImageField(upload_to=cover_upload_path, blank=True, null=True)
    cover_position_x  = models.PositiveSmallIntegerField(
        default=50, validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Horizontal focus point for cover photo (0–100).",
    )
    cover_position_y  = models.PositiveSmallIntegerField(
        default=50, validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Vertical focus point for cover photo (0–100).",
    )

    # Selected travel types (chips), stored as list of strings
    # Keep null=True for back-compat with existing rows; views guard with or [].
    travel_types = models.JSONField(default=list, blank=True, null=True)

    # Subscription (Ad-Free / Free)
    subscription_type  = models.CharField(
        max_length=20, choices=SUBSCRIPTION_CHOICES, default="free", blank=True, null=True
    )
    billing_cycle      = models.CharField(max_length=20, blank=True, null=True)
    stripe_customer_id = models.CharField(max_length=255, blank=True, null=True)

    # Gamification
    points              = models.IntegerField(default=0)
    badges              = models.JSONField(default=list, blank=True)
    influencer_earnings = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)

    # Widget layouts (React grids)
    dashboard_layout = models.JSONField(default=list, blank=True)
    profile_layout   = models.JSONField(default=list, blank=True)

    # Manual widget selections
    countries_manual    = models.JSONField(default=list, blank=True, null=True, db_column="countries_visited")
    saved_guides_manual = models.JSONField(default=list, blank=True)
    trips_manual        = models.JSONField(default=list, blank=True)

    # Owner-curated/custom widgets store
    profile_widgets_data = models.JSONField(default=dict, blank=True)

    # Guide economy
    guide_credits = models.PositiveIntegerField(default=0)
    reviews_toward_next_credit = models.PositiveIntegerField(default=0)

    # Messaging preference
    MESSAGING_POLICY_CHOICES = [
        ("crew_only", "Only my Travel Crew"),
        ("no_one", "No one"),
    ]
    messaging_policy = models.CharField(
        max_length=16,
        choices=MESSAGING_POLICY_CHOICES,
        default="crew_only",
        help_text="Who can send you private messages?",
    )

    class Meta:
        indexes = [
            models.Index(fields=["public_slug"]),
        ]

    def __str__(self):
        return f"{self.user.email}'s Profile"

    def _build_base_slug(self):
        base = slugify(self.display_name) or slugify(f"{self.first_name}-{self.last_name}") \
               or slugify(self.user.email.split("@")[0])
        return base or f"user-{self.user_id}"

    def save(self, *args, **kwargs):
        # Assign a unique public_slug if missing
        if not self.public_slug:
            base = self._build_base_slug()
            slug = base
            counter = 1
            while Profile.objects.filter(public_slug=slug).exclude(pk=self.pk).exists():
                counter += 1
                slug = f"{base}-{counter}"
            self.public_slug = slug
        super().save(*args, **kwargs)

    # --- Messaging guard ---
    def allows_message_from(self, sender_user) -> bool:
        """
        True if 'sender_user' is allowed to message this profile's user
        under the current messaging_policy.
        """
        if self.messaging_policy == "no_one":
            return False
        me = self.user
        if not sender_user or sender_user == me:
            return False
        # crew_only: sender must be in my Travel Crew (followers ∪ following)
        return (
            UserFollow.objects.filter(follower=sender_user, followee=me).exists() or
            UserFollow.objects.filter(follower=me, followee=sender_user).exists()
        )


# ---------------------------------------------------------------------
# Social graph
# ---------------------------------------------------------------------

class UserFollow(models.Model):
    follower   = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="following"
    )
    followee   = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="followers"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("follower", "followee")
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.follower.email} → {self.followee.email}"


# ---------------------------------------------------------------------
# Signals: auto-create a Profile when a user is created
# ---------------------------------------------------------------------

@receiver(post_save, sender=CustomUser)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.get_or_create(user=instance)