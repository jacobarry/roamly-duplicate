# users/apps.py
import os
from django.apps import AppConfig

class UsersConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "users"

    def ready(self):
        # Allow disabling signals via env for debugging
        if os.environ.get("DISABLE_USER_SIGNALS") == "1":
            return
        # Import once; dispatch_uids in signals guarantee single connection
        from . import signals  # noqa: F401