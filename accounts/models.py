# accounts/models.py

from django.conf import settings
from django.db import models

class LoyaltyMembership(models.Model):
    """
    A user’s loyalty or rewards program enrollment.
    """
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='loyalty_memberships'
    )
    program_name = models.CharField(
        max_length=100,
        help_text="e.g. Hilton Honors, United MileagePlus"
    )
    membership_id = models.CharField(
        max_length=50,
        help_text="Your account number or membership ID"
    )
    status = models.CharField(
        max_length=20,
        choices=[
            ('active',   'Active'),
            ('expired',  'Expired'),
            ('inactive', 'Inactive'),
        ],
        default='active'
    )
    points_balance = models.PositiveBigIntegerField(
        null=True, blank=True,
        help_text="Current points or miles balance"
    )
    joined_date = models.DateField(
        null=True, blank=True,
        help_text="When you first enrolled (if known)"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'program_name', 'membership_id')

    def __str__(self):
        return f"{self.user.get_username()} – {self.program_name} ({self.membership_id})"
