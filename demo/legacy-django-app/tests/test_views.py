"""Tests for legacy-django-app verifying default behavior and @override_settings."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import django
from django.test import Client, override_settings

DEMO_ROOT = Path(__file__).resolve().parent.parent
if str(DEMO_ROOT) not in sys.path:
    sys.path.insert(0, str(DEMO_ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()


def test_checkout_default_is_legacy() -> None:
    client = Client()
    resp = client.get("/checkout/")
    assert resp.status_code == 200
    assert resp.json() == {"flow": "legacy_checkout"}

    summary = client.get("/checkout/summary/")
    assert summary.json() == {"new_checkout_enabled": False}


@override_settings(ENABLE_NEW_CHECKOUT=True)
def test_checkout_override_settings_enables_v2() -> None:
    client = Client()
    resp = client.get("/checkout/")
    assert resp.status_code == 200
    assert resp.json() == {"flow": "v2_checkout"}


def test_search_default_is_beta() -> None:
    client = Client()
    resp = client.get("/search/")
    assert resp.status_code == 200
    assert resp.json() == {"search": "beta_vector"}


def test_theme_dark_mode_api_default_is_false() -> None:
    client = Client()
    resp = client.get("/theme/")
    assert resp.status_code == 200
    assert resp.json() == {"dark_mode_api": False}
