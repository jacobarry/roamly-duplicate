from django.db import models

# Create your models here.
from django.conf import settings
from django.db import models
from django.utils import timezone

class Tip(models.Model):
    """
    A single community tip/advice entry.
    """
    user        = models.ForeignKey(
                      settings.AUTH_USER_MODEL,
                      on_delete=models.CASCADE,
                      related_name='insights'
                  )
    location    = models.CharField(
                      max_length=255,
                      help_text="e.g. Paris, France or Tokyo"
                  )
    title       = models.CharField(max_length=255)
    content     = models.TextField()
    upvotes     = models.PositiveIntegerField(default=0)
    created_at  = models.DateTimeField(auto_now_add=True)
    updated_at  = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-upvotes', '-created_at']
        indexes = [
            models.Index(fields=['location']),
        ]

    def __str__(self):
        return f"{self.title} @ {self.location}"


class TipVote(models.Model):
    """
    Records when a user upvotes or removes their vote on a Tip.
    """
    user       = models.ForeignKey(
                     settings.AUTH_USER_MODEL,
                     on_delete=models.CASCADE
                 )
    tip        = models.ForeignKey(
                     Tip,
                     on_delete=models.CASCADE,
                     related_name='votes'
                 )
    is_upvote  = models.BooleanField(default=True)
    voted_at   = models.DateTimeField(default=timezone.now)

    class Meta:
        unique_together = ('user', 'tip')
