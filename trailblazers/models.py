# trailblazers/models.py
from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.text import slugify
from django.urls import reverse
from django.db.models.signals import post_save
from django.dispatch import receiver

# ---------------------------------------------------------------------
# Configurable eligibility thresholds (override in settings.py if needed)
# ---------------------------------------------------------------------
TRAILBLAZER_MIN_APPROVED_REVIEWS = getattr(
    settings, "TRAILBLAZER_MIN_APPROVED_REVIEWS", 100
)
TRAILBLAZER_MIN_UPVOTES = getattr(
    settings, "TRAILBLAZER_MIN_UPVOTES", 0
)


# ---------------------------------------------------------------------
# 1) Trailblazer Application (manual review/approval)
# ---------------------------------------------------------------------
class TrailblazerApplication(models.Model):
    STATUS_PENDING  = "pending"
    STATUS_APPROVED = "approved"
    STATUS_REJECTED = "rejected"
    STATUS_CHOICES = [
        (STATUS_PENDING,  "Pending"),
        (STATUS_APPROVED, "Approved"),
        (STATUS_REJECTED, "Rejected"),
    ]

    user         = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    bio          = models.TextField()
    motivation   = models.TextField()
    status       = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
    submitted_at = models.DateTimeField(auto_now_add=True)
    reviewed_at  = models.DateTimeField(null=True, blank=True)

    def __str__(self) -> str:
        return f"{getattr(self.user, 'email', self.user_id)} — {self.get_status_display()}"


# ---------------------------------------------------------------------
# 2) Eligibility tracking (auto-created on user create)
# ---------------------------------------------------------------------
class TrailblazerProgress(models.Model):
    user           = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    approved_reviews = models.IntegerField(default=0)
    total_upvotes    = models.IntegerField(default=0)
    eligible         = models.BooleanField(default=False)
    last_updated     = models.DateTimeField(auto_now=True)

    def recalc_from_reviews(self) -> bool:
        """
        Recalculate stats from the reviews app (approved + upvotes) and
        update eligibility according to thresholds.
        """
        try:
            from reviews.models import Review  # local import to avoid circulars
        except Exception:
            # If reviews app isn't ready, keep current numbers.
            return self.eligible

        qs = Review.objects.filter(user=self.user, status="approved")
        self.approved_reviews = qs.count()

        # If you store upvotes per review in a field "upvotes"
        agg = qs.aggregate(total=models.Sum("upvotes"))
        self.total_upvotes = int(agg.get("total") or 0)

        self.eligible = (
            self.approved_reviews >= TRAILBLAZER_MIN_APPROVED_REVIEWS
            and self.total_upvotes >= TRAILBLAZER_MIN_UPVOTES
        )
        self.save(update_fields=["approved_reviews", "total_upvotes", "eligible", "last_updated"])
        return self.eligible

    def __str__(self) -> str:
        return f"Progress<{self.user_id}>: {self.approved_reviews} approved, {self.total_upvotes} upvotes, eligible={self.eligible}"


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_progress_tracker(sender, instance, created, **kwargs):
    if created:
        TrailblazerProgress.objects.create(user=instance)


# ---------------------------------------------------------------------
# 3) Public Trailblazer Profile (what fans see)
# ---------------------------------------------------------------------
def tb_cover_upload(instance, filename):
    return f"trailblazers/{instance.owner_id}/covers/{filename}"

def tb_avatar_upload(instance, filename):
    return f"trailblazers/{instance.owner_id}/avatars/{filename}"

class TrailblazerProfile(models.Model):
    owner        = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="trailblazer_profile",
    )
    display_name = models.CharField(max_length=100, blank=True)
    slug         = models.SlugField(unique=True, blank=True)
    tagline      = models.CharField(max_length=255, blank=True)
    bio          = models.TextField(blank=True)

    cover_image  = models.ImageField(upload_to=tb_cover_upload, null=True, blank=True)
    profile_image= models.ImageField(upload_to=tb_avatar_upload, null=True, blank=True)

    tip_url           = models.URLField(blank=True)  # BuyMeACoffee, etc.
    external_store_url= models.URLField(blank=True)

    layout_config = models.JSONField(
        default=list, blank=True,
        help_text="Order/type of public widgets; e.g. ['hero','stats','storefront','map']"
    )

    is_enabled  = models.BooleanField(default=True)
    unlocked_at = models.DateTimeField(null=True, blank=True)
    created_at  = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "Trailblazer Profile"
        verbose_name_plural = "Trailblazer Profiles"

    def __str__(self) -> str:
        return self.display_name or getattr(self.owner, "email", str(self.owner_id))

    def save(self, *args, **kwargs):
        # Default display_name if absent
        if not self.display_name:
            email = getattr(self.owner, "email", "")
            self.display_name = email.split("@")[0] if email else f"user-{self.owner_id}"

        # Unique slug generation
        if not self.slug:
            base = slugify(self.display_name) or f"tb-{self.owner_id}"
            slug = base
            n = 1
            while TrailblazerProfile.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                n += 1
                slug = f"{base}-{n}"
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("trailblazers:public_profile", kwargs={"slug": self.slug})


# ---------------------------------------------------------------------
# 4) Earnings (optional analytics / payouts later)
# ---------------------------------------------------------------------
class TrailblazerEarning(models.Model):
    SOURCE_SUBSCRIPTION = "Subscription"
    SOURCE_GUIDE_SALE   = "Guide Sale"
    SOURCE_TIP          = "Tip"
    SOURCE_OTHER        = "Other"

    user       = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    amount     = models.DecimalField(max_digits=8, decimal_places=2)
    source     = models.CharField(max_length=100, default=SOURCE_OTHER)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        who = getattr(self.user, "email", self.user_id)
        return f"{who} — ${self.amount} from {self.source}"


# ---------------------------------------------------------------------
# 5) Storefront: Products & Services
# ---------------------------------------------------------------------
def tb_upload_path(instance, filename):
    return f"trailblazers/{instance.owner_id}/assets/{filename}"

class TBProduct(models.Model):
    owner       = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="tb_products")
    title       = models.CharField(max_length=120)
    slug        = models.SlugField(max_length=140, blank=True)
    short_desc  = models.CharField(max_length=180, blank=True)
    long_desc   = models.TextField(blank=True)
    price_cents = models.PositiveIntegerField(default=0)  # 1299 => $12.99
    currency    = models.CharField(max_length=8, default="USD")
    image       = models.ImageField(upload_to=tb_upload_path, blank=True)
    digital_file= models.FileField(upload_to=tb_upload_path, blank=True)  # optional
    external_url= models.URLField(blank=True)  # off-platform checkout
    tags        = models.JSONField(default=list, blank=True)
    is_active   = models.BooleanField(default=True)
    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "slug"], name="uniq_tbproduct_owner_slug"
            )
        ]

    def __str__(self) -> str:
        return self.title

    @property
    def price_display(self) -> str:
        return f"{self.currency} {self.price_cents/100:.2f}"

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)[:120] or "product"
            slug = base
            n = 1
            while TBProduct.objects.filter(owner=self.owner, slug=slug).exclude(pk=self.pk).exists():
                n += 1
                slug = f"{base}-{n}"
            self.slug = slug[:140]
        super().save(*args, **kwargs)


class TBService(models.Model):
    owner            = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="tb_services")
    title            = models.CharField(max_length=120)
    slug             = models.SlugField(max_length=140, blank=True)
    description      = models.TextField(blank=True)
    price_cents      = models.PositiveIntegerField(default=0)
    currency         = models.CharField(max_length=8, default="USD")
    duration_minutes = models.PositiveIntegerField(default=60)
    booking_url      = models.URLField(blank=True)  # Calendly, OnceHub, etc.
    is_active        = models.BooleanField(default=True)
    created_at       = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "slug"], name="uniq_tbservice_owner_slug"
            )
        ]

    def __str__(self) -> str:
        return self.title

    @property
    def price_display(self) -> str:
        return f"{self.currency} {self.price_cents/100:.2f}"

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)[:120] or "service"
            slug = base
            n = 1
            while TBService.objects.filter(owner=self.owner, slug=slug).exclude(pk=self.pk).exists():
                n += 1
                slug = f"{base}-{n}"
            self.slug = slug[:140]
        super().save(*args, **kwargs)