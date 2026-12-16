"""
Django settings for the LearnSpace backend.

Values that differ between your computer and a live server are read from
environment variables, with safe defaults for local development.
"""

import json
import os
import sys
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def env_bool(name, default=False):
    return os.environ.get(name, str(default)).lower() in {"1", "true", "yes", "on"}


# Local development uses this throwaway key. Set DJANGO_SECRET_KEY on any real server.
SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "django-insecure-dev-only-change-me-learnspace",
)

# Vercel sets VERCEL=1 on its build and servers.
ON_VERCEL = bool(os.environ.get("VERCEL"))

DEBUG = env_bool("DJANGO_DEBUG", not ON_VERCEL)

ALLOWED_HOSTS = [
    h.strip()
    for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    if h.strip()
]

CSRF_TRUSTED_ORIGINS = [
    o.strip()
    for o in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",")
    if o.strip()
]

if ON_VERCEL:
    # Every Vercel address of this project (production and previews).
    ALLOWED_HOSTS.append(".vercel.app")
    CSRF_TRUSTED_ORIGINS.append("https://*.vercel.app")

INSTALLED_APPS = [
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "accounts",
    "courses",
    "contact",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "accounts.auth.AuthMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "learnspace.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "accounts.auth.user_context",
                "django.contrib.messages.context_processors.messages",
                "accounts.context_processors.firebase",
            ],
        },
    },
]

WSGI_APPLICATION = "learnspace.wsgi.application"

# No local database. Everything is stored in Cloud Firestore (see
# learnspace/store.py), and sign-in sessions live in a signed cookie that only
# holds the person's Firebase user ID (see accounts/auth.py). The cookie is
# signed with SECRET_KEY, so set DJANGO_SECRET_KEY on any real server.
DATABASES = {}

SESSION_ENGINE = "django.contrib.sessions.backends.signed_cookies"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_AGE = 60 * 60 * 24 * 14  # "Keep me signed in" lasts two weeks.
MESSAGE_STORAGE = "django.contrib.messages.storage.cookie.CookieStorage"

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Emails (password reset links, contact notifications) print to the terminal
# until you configure a real mail server through these variables.
EMAIL_BACKEND = os.environ.get(
    "DJANGO_EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend"
)
EMAIL_HOST = os.environ.get("DJANGO_EMAIL_HOST", "localhost")
EMAIL_PORT = int(os.environ.get("DJANGO_EMAIL_PORT", "25"))
EMAIL_HOST_USER = os.environ.get("DJANGO_EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("DJANGO_EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("DJANGO_EMAIL_USE_TLS", False)
DEFAULT_FROM_EMAIL = os.environ.get("DJANGO_DEFAULT_FROM_EMAIL", "LearnSpace <no-reply@learnspace.local>")
CONTACT_NOTIFY_EMAIL = os.environ.get("DJANGO_CONTACT_NOTIFY_EMAIL", "")

if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_CONTENT_TYPE_NOSNIFF = True


# ---------------------------------------------------------------------------
# Firebase Authentication
#
# Sign-in and sign-up go through Firebase, which needs both of these:
#   1. The web app config from the Firebase console, either in the
#      FIREBASE_WEB_CONFIG variable (as JSON) or in firebase-web-config.json
#      next to manage.py.
#   2. A service account key: its JSON in FIREBASE_SERVICE_ACCOUNT, a path in
#      FIREBASE_CREDENTIALS, or firebase-service-account.json next to
#      manage.py. Keep it secret.
# Without them nobody can sign in, and data is only kept in memory.
# ---------------------------------------------------------------------------


def _load_firebase_web_config():
    raw = os.environ.get("FIREBASE_WEB_CONFIG")
    if raw:
        return json.loads(raw)
    path = BASE_DIR / "firebase-web-config.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return None


FIREBASE_WEB_CONFIG = _load_firebase_web_config()

# On a host such as Vercel, put the whole key file's JSON in the
# FIREBASE_SERVICE_ACCOUNT variable instead of uploading the file.
_default_key = BASE_DIR / "firebase-service-account.json"
if os.environ.get("FIREBASE_SERVICE_ACCOUNT"):
    FIREBASE_CREDENTIALS = json.loads(os.environ["FIREBASE_SERVICE_ACCOUNT"])
else:
    FIREBASE_CREDENTIALS = os.environ.get("FIREBASE_CREDENTIALS") or (str(_default_key) if _default_key.exists() else "")

FIREBASE_ENABLED = bool(FIREBASE_WEB_CONFIG and FIREBASE_CREDENTIALS)

if FIREBASE_CREDENTIALS:
    import importlib.util

    if importlib.util.find_spec("firebase_admin") is None:
        # Usually means the server was started with the computer's own Python
        # instead of the project's virtual environment.
        raise ImproperlyConfigured(
            "The firebase-admin package isn't installed for this Python ("
            + sys.executable
            + "). Start the site with the project's virtual environment: "
            r".venv\Scripts\python manage.py runserver"
            " (or run 'pip install -r requirements.txt' first)."
        )

# Where courses, enrolments and contact messages are kept: "firestore" when a
# service account key is set up, otherwise "memory" (lost on restart; for
# trying the site out only). DATA_BACKEND overrides the choice.
DATA_BACKEND = os.environ.get("DATA_BACKEND") or ("firestore" if FIREBASE_CREDENTIALS else "memory")

# Where the "Admin" links on the site point: the Firebase console.
FIREBASE_CONSOLE_URL = "https://console.firebase.google.com/project/{}/firestore".format(
    (FIREBASE_WEB_CONFIG or {}).get("projectId", "_")
)

# The version of the Firebase JavaScript SDK the sign-in pages load.
FIREBASE_JS_SDK_VERSION = "13.5.0"

# Lets the "Continue with Google" pop-up report back to the page that opened it.
# Django's default ("same-origin") would break Firebase's pop-up sign-in.
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin-allow-popups"
