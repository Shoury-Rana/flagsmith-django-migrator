"""Django settings for legacy-django-app demo."""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.getenv("SECRET_KEY", "demo-insecure-secret-key")
DEBUG = os.getenv("DEBUG", "false").lower() == "true"
ALLOWED_HOSTS = ["*"]

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///db.sqlite3")
STRIPE_API_KEY = os.getenv("STRIPE_API_KEY", "")

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "shop",
]

ROOT_URLCONF = "config.urls"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Legacy feature switches targeted for Flagsmith migration
ENABLE_NEW_CHECKOUT = os.getenv("ENABLE_NEW_CHECKOUT", "false").lower() == "true"
ENABLE_BETA_SEARCH = os.environ.get("ENABLE_BETA_SEARCH", "true").lower() == "true"
FEATURE_FLAGS = {
    "DARK_MODE_API": False,
}
