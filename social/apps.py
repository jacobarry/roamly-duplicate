from django.apps import AppConfig


class SocialConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'social'

# social/apps.py
from django.apps import AppConfig

class SocialConfig(AppConfig):
    name = "social"

    def ready(self):
        from . import signals  # noqa: F401