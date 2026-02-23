# roamly_project/settings.py
import os
import logging
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

# ------------------------------------------------------------------------------
# Paths / helpers
# ------------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent


def _env(name: str, default: str = "") -> str:
    v = os.getenv(name)
    return v if (v is not None and str(v).strip() != "") else default


def _truthy(v) -> bool:
    return str(v).strip().lower() in ("1", "true", "t", "yes", "y", "on")


# Cloud Run marker
IS_CLOUD_RUN = bool(os.environ.get("K_SERVICE"))

# ------------------------------------------------------------------------------
# Core security
# ------------------------------------------------------------------------------
# In production you MUST set SECRET_KEY via env/secret
SECRET_KEY = _env("SECRET_KEY", "django-insecure-CHANGE-ME-SET-SECRET_KEY-IN-PROD")

DEBUG = _truthy(_env("DEBUG", "False"))
DEBUG_PROPAGATE_EXCEPTIONS = _truthy(_env("DEBUG_PROPAGATE_EXCEPTIONS", "False"))


# ------------------------------------------------------------------------------
# Hosts / CSRF
# ------------------------------------------------------------------------------
env_hosts = _env("DJANGO_ALLOWED_HOSTS", "")
if env_hosts:
    ALLOWED_HOSTS = [h.strip() for h in env_hosts.split(",") if h.strip()]
else:
    # local dev fallback
    ALLOWED_HOSTS = ["127.0.0.1", "localhost", "0.0.0.0"]

# Cloud Run safety: allow service URL hostnames even if env is incomplete
if IS_CLOUD_RUN:
    for h in (".run.app", ".a.run.app"):
        if h not in ALLOWED_HOSTS:
            ALLOWED_HOSTS.append(h)

env_csrf = _env("DJANGO_CSRF_TRUSTED_ORIGINS", "")
if env_csrf:
    CSRF_TRUSTED_ORIGINS = [o.strip() for o in env_csrf.split(",") if o.strip()]
else:
    # Derive from ALLOWED_HOSTS
    CSRF_TRUSTED_ORIGINS = []
    for h in ALLOWED_HOSTS:
        if h in ("127.0.0.1", "localhost", "0.0.0.0"):
            continue
        if h.startswith("."):
            # Django expects https://*.domain.tld
            CSRF_TRUSTED_ORIGINS.append(f"https://*{h}")
        else:
            CSRF_TRUSTED_ORIGINS.append(f"https://{h}")

# Cloud Run proxy headers (Cloud Run terminates TLS and forwards proto)
if _truthy(_env("USE_X_FORWARDED_HOST", "1" if IS_CLOUD_RUN else "0")):
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    USE_X_FORWARDED_HOST = True


# ------------------------------------------------------------------------------
# Production hardening
# ------------------------------------------------------------------------------
if not DEBUG:
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

    SECURE_HSTS_SECONDS = int(_env("SECURE_HSTS_SECONDS", str(60 * 60 * 24 * 7)))  # 1 week
    SECURE_HSTS_INCLUDE_SUBDOMAINS = _truthy(_env("SECURE_HSTS_INCLUDE_SUBDOMAINS", "True"))
    SECURE_HSTS_PRELOAD = _truthy(_env("SECURE_HSTS_PRELOAD", "True"))
else:
    SECURE_SSL_REDIRECT = False
    SESSION_COOKIE_SECURE = False
    CSRF_COOKIE_SECURE = False

    SECURE_HSTS_SECONDS = 0
    SECURE_HSTS_INCLUDE_SUBDOMAINS = False
    SECURE_HSTS_PRELOAD = False

X_FRAME_OPTIONS = "DENY"
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"


# ------------------------------------------------------------------------------
# Applications
# ------------------------------------------------------------------------------
INSTALLED_APPS = [
    # Django
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",

    # Third-party
    "storages",
    "widget_tweaks",
    "rest_framework",

    # Project apps
    "home",
    "reviews.apps.ReviewsConfig",
    "admin_dashboard",
    "users.apps.UsersConfig",
    "guides",
    "planner",
    "accounts",
    "insights",
    "terminal",
    "trailblazers.apps.TrailblazersConfig",
    "social",
    "places",
]


# ------------------------------------------------------------------------------
# Middleware (ORDER MATTERS)
# ------------------------------------------------------------------------------
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",

    # WhiteNoise MUST be directly after SecurityMiddleware
    "whitenoise.middleware.WhiteNoiseMiddleware",

    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",

    "users.middleware.ensure_profile_middleware",
]

ROOT_URLCONF = "roamly_project.urls"
WSGI_APPLICATION = "roamly_project.wsgi.application"


# ------------------------------------------------------------------------------
# Templates
# ------------------------------------------------------------------------------
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "reviews.context_processors.unread_notification_count",
                "terminal.context_processors.global_feed_snippets",
            ],
        },
    },
]


# ------------------------------------------------------------------------------
# Database
# ------------------------------------------------------------------------------
DB_ENGINE = _env("DB_ENGINE", "")

# Default Cloud SQL socket host in Cloud Run (prevents blank HOST crashes)
DEFAULT_CLOUDSQL_HOST = ""
if IS_CLOUD_RUN:
    DEFAULT_CLOUDSQL_HOST = _env(
        "CLOUDSQL_HOST",
        "/cloudsql/iron-entropy-458223-j8:us-central1:roamly-db",
    )

if DB_ENGINE.startswith("django.db.backends.postgresql"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": _env("DB_NAME", "roamly"),
            "USER": _env("DB_USER", "roamly"),
            "PASSWORD": _env("DB_PASSWORD", ""),
            "HOST": _env("DB_HOST", DEFAULT_CLOUDSQL_HOST if IS_CLOUD_RUN else "127.0.0.1"),
            "PORT": _env("DB_PORT", "5432"),
        }
    }
else:
    # Local fallback only
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": _env("DB_NAME", str(BASE_DIR / "db.sqlite3")),
        }
    }


# ------------------------------------------------------------------------------
# Auth
# ------------------------------------------------------------------------------
AUTH_USER_MODEL = "users.CustomUser"
LOGIN_URL = "/users/login/"
LOGIN_REDIRECT_URL = "/terminal/"
LOGOUT_REDIRECT_URL = "/"


# ------------------------------------------------------------------------------
# I18N / TZ
# ------------------------------------------------------------------------------
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True


# ------------------------------------------------------------------------------
# Static & Media (Admin-safe + Cloud Run-safe)
# ------------------------------------------------------------------------------
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

_static_dirs = [
    BASE_DIR / "static",
    BASE_DIR / "frontend" / "dist",
]
STATICFILES_DIRS = [p for p in _static_dirs if p.exists()]

STORAGES = {
    "staticfiles": {
        # Required for admin + cache-busting + WhiteNoise
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
}

# Optional media in GCS
USE_GS = _truthy(_env("USE_GS", "1" if IS_CLOUD_RUN else "0"))
GS_BUCKET_NAME = _env("GS_BUCKET_NAME", "").strip()
GS_LOCATION = _env("GS_LOCATION", "media").strip().strip("/")

if USE_GS and GS_BUCKET_NAME:
    STORAGES["default"]["BACKEND"] = "storages.backends.gcloud.GoogleCloudStorage"
    GS_DEFAULT_ACL = None
    GS_QUERYSTRING_AUTH = False
    GS_FILE_OVERWRITE = False

    if GS_LOCATION:
        MEDIA_URL = f"https://storage.googleapis.com/{GS_BUCKET_NAME}/{GS_LOCATION}/"
    else:
        MEDIA_URL = f"https://storage.googleapis.com/{GS_BUCKET_NAME}/"
else:
    MEDIA_URL = "/media/"
    MEDIA_ROOT = BASE_DIR / "media"


# ------------------------------------------------------------------------------
# Third-party API keys (IMPORTANT: define attributes even if empty)
# ------------------------------------------------------------------------------
OPENAI_API_KEY = _env("OPENAI_API_KEY", "")
OPENAI_ORG_ID = _env("OPENAI_ORG_ID", "")
OPENAI_PROJECT_ID = _env("OPENAI_PROJECT_ID", "")
OPENAI_MODEL_GUIDE = _env("OPENAI_MODEL_GUIDE", "gpt-4o-mini")

GOOGLE_PLACES_API_KEY = _env("GOOGLE_PLACES_API_KEY", "")


# ------------------------------------------------------------------------------
# REST Framework
# ------------------------------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
        *([] if not DEBUG else ["rest_framework.renderers.BrowsableAPIRenderer"]),
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticatedOrReadOnly",
    ],
}


# ------------------------------------------------------------------------------
# Logging
# ------------------------------------------------------------------------------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"simple": {"format": "%(levelname)s %(name)s: %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "simple"}},
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {
        "django.request": {"handlers": ["console"], "level": "ERROR", "propagate": False},
    },
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"