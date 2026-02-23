# users/signals.py
import os
from django.conf import settings
from django.db import transaction, IntegrityError
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Profile

# -- Create a Profile exactly once per user ------------------------------------
@receiver(post_save, sender=settings.AUTH_USER_MODEL, dispatch_uid="users.create_profile_once")
def create_user_profile(sender, instance, created, **kwargs):
    if not created:
        return
    # If something else already created a Profile, do nothing.
    # get_or_create inside a transaction prevents duplicate rows under race.
    try:
        with transaction.atomic():
            Profile.objects.get_or_create(user=instance)
    except IntegrityError:
        # Another parallel create won the race; fine.
        pass


# -- (Optional) Review -> add country to user's manual list --------------------
# Guarded by env var so we can disable quickly if it misbehaves.
if os.environ.get("DISABLE_REVIEW_COUNTRY_SIGNAL") != "1":
    try:
        from reviews.models import Review  # import only if app is present

        @receiver(post_save, sender=Review, dispatch_uid="users.add_review_country")
        def add_review_country(sender, instance, created, **kwargs):
            # Only on new, approved reviews
            if not created or getattr(instance, "status", "") != "approved":
                return

            # Try to extract a country in a robust way
            country = None
            csv = getattr(instance, "city_state_country", None)
            if isinstance(csv, str) and csv.strip():
                parts = [p.strip() for p in csv.split(",") if p.strip()]
                if parts:
                    country = parts[-1]
            elif hasattr(instance, "country") and getattr(instance, "country"):
                country = str(instance.country)

            if not country:
                return

            # Update the user's manual countries list that the UI already uses
            profile = getattr(instance.user, "profile", None)
            if not profile:
                # If the profile somehow does not exist yet, create one safely
                try:
                    with transaction.atomic():
                        profile, _ = Profile.objects.get_or_create(user=instance.user)
                except IntegrityError:
                    profile = getattr(instance.user, "profile", None)

            if not profile:
                return

            current = set(profile.countries_manual or [])
            if country not in current:
                current.add(country)
                profile.countries_manual = sorted(current)
                profile.save(update_fields=["countries_manual"])
    except Exception:
        # If importing Review fails (e.g., app not ready), skip the optional hook
        pass