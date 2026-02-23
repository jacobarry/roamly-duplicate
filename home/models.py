from django.db import models


class ContactMessage(models.Model):
    name       = models.CharField(max_length=100)
    email      = models.EmailField()
    subject    = models.CharField(max_length=255)
    message    = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"[{self.created_at:%Y-%m-%d}] {self.subject} from {self.name}"


class WaitlistUser(models.Model):
    """Someone who joined the Roamly early access waitlist."""
    email = models.EmailField(unique=True)
    first_name = models.CharField(max_length=120, blank=True, default="")
    how_did_you_hear = models.CharField(max_length=255, blank=True, default="")
    source = models.CharField(
        max_length=50,
        default="landing",
        help_text="Source of signup (landing, social, referral, etc.)"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.email} ({self.source})"