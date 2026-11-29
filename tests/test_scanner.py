"""Unit tests for scripts/scan_django_flags.py."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from scan_django_flags import scan_repository  # noqa: E402


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def test_scanner_detects_env_and_dict_flags_and_excludes_secrets(tmp_path: Path) -> None:
    _write(
        tmp_path / "config" / "settings.py",
        '''import os

SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret")
DEBUG = os.getenv("DEBUG", "false").lower() == "true"
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///db.sqlite3")
STRIPE_API_KEY = os.getenv("STRIPE_API_KEY", "")

ENABLE_NEW_CHECKOUT = os.getenv("ENABLE_NEW_CHECKOUT", "false").lower() == "true"
ENABLE_BETA_SEARCH = os.environ.get("ENABLE_BETA_SEARCH", "true").lower() == "true"
FEATURE_FLAGS = {
    "DARK_MODE_API": False,
    "NEW_REPORTING": True,
}
''',
    )
    _write(
        tmp_path / "shop" / "views.py",
        '''from django.conf import settings
from django.test import override_settings

def checkout(request):
    if settings.ENABLE_NEW_CHECKOUT:
        return "new"
    return "old"

def search(request):
    if settings.ENABLE_BETA_SEARCH and settings.FEATURE_FLAGS["DARK_MODE_API"]:
        return "beta-dark"
    return "classic"
''',
    )
    _write(
        tmp_path / "tests" / "test_views.py",
        '''from django.test import override_settings

@override_settings(ENABLE_NEW_CHECKOUT=True)
def test_checkout_override():
    pass
''',
    )

    plan = scan_repository(tmp_path)
    names = {c["name"]: c for c in plan["candidates"]}

    assert set(names.keys()) == {
        "ENABLE_NEW_CHECKOUT",
        "ENABLE_BETA_SEARCH",
        "DARK_MODE_API",
        "NEW_REPORTING",
    }
    assert names["ENABLE_NEW_CHECKOUT"]["flagsmith_key"] == "enable_new_checkout"
    assert names["ENABLE_NEW_CHECKOUT"]["default"] is False
    assert len(names["ENABLE_NEW_CHECKOUT"]["usages"]) == 1

    assert names["ENABLE_BETA_SEARCH"]["default"] is True
    assert names["DARK_MODE_API"]["default"] is False
    assert names["NEW_REPORTING"]["default"] is True

    excluded_names = {e["name"] for e in plan["excluded"]}
    assert {"SECRET_KEY", "DEBUG", "DATABASE_URL", "STRIPE_API_KEY"} <= excluded_names

    assert len(plan["test_overrides"]) == 1
    assert plan["test_overrides"][0]["setting_name"] == "ENABLE_NEW_CHECKOUT"


def test_scanner_detects_normalization_collisions(tmp_path: Path) -> None:
    _write(
        tmp_path / "config" / "settings.py",
        '''import os
ENABLE_FOO = os.getenv("ENABLE_FOO", "false").lower() == "true"
FEATURE_FLAGS = {"enable_foo": True}
''',
    )
    plan = scan_repository(tmp_path)
    assert "enable_foo" in plan["collisions"]
    assert all(c["confidence"] == "low" for c in plan["candidates"])
