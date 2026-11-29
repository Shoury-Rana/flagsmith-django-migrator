"""Unit tests for provisioning, surgical AST migration, fallback, and rollback."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

from django.conf import settings
from django.test import override_settings

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from apply_migration import apply_migration, rollback_migration  # noqa: E402
from provision_flags import provision_flags  # noqa: E402
from scan_django_flags import scan_repository  # noqa: E402


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def test_provision_flags_never_passes_enabled_on_create_and_verifies() -> None:
    calls: list[list[str]] = []

    def _runner(cmd: list[str]) -> tuple[int, str, str]:
        calls.append(cmd)
        joined = " ".join(cmd)
        if "config" in joined:
            return 0, json.dumps({"project": "demo", "environment": "Development"}), ""
        if "feature create" in joined:
            assert "--enabled" not in cmd
            return 0, json.dumps({"id": 10, "name": cmd[3]}), ""
        if "flag update" in joined:
            return 0, "", ""
        if "evaluate" in joined:
            key = cmd[2]
            return 0, json.dumps({"enabled": key == "enable_beta", "value": None}), ""
        return 1, "", f"unexpected: {joined}"

    plan = {
        "candidates": [
            {"name": "ENABLE_ALPHA", "flagsmith_key": "enable_alpha", "default": False, "action": "create"},
            {"name": "ENABLE_BETA", "flagsmith_key": "enable_beta", "default": True, "action": "create"},
            {"name": "ENABLE_EXISTING", "flagsmith_key": "enable_existing", "default": True, "action": "reuse"},
        ]
    }
    res = provision_flags(plan, apply=True, runner=_runner)
    assert res["applied"] is True
    assert any("flag update enable_alpha --disable" in " ".join(c) for c in calls)
    assert any("flag update enable_beta --enable" in " ".join(c) for c in calls)


def test_surgical_migration_preserves_unicode_comments_is_idempotent_and_rolls_back(tmp_path: Path) -> None:
    settings_file = tmp_path / "config" / "settings.py"
    views_file = tmp_path / "shop" / "views.py"

    original_settings = '''import os

# Keep this comment intact: café ☕
SECRET_KEY = "test-secret"
ENABLE_NEW_CHECKOUT = os.getenv("ENABLE_NEW_CHECKOUT", "false").lower() == "true"
ENABLE_BETA_SEARCH = os.environ.get("ENABLE_BETA_SEARCH", "true").lower() == "true"
'''
    original_views = '''from django.conf import settings


# Greeting: café 🚀
def checkout(request):
    # Inline comment must stay
    if settings.ENABLE_NEW_CHECKOUT:
        return "new"
    return "old"
'''
    _write(tmp_path / "config" / "__init__.py", "")
    _write(settings_file, original_settings)
    _write(tmp_path / "shop" / "__init__.py", "")
    _write(views_file, original_views)

    plan = scan_repository(tmp_path)
    for c in plan["candidates"]:
        c["action"] = "create"

    # Dry-run must not write anything
    dry = apply_migration(plan, tmp_path, apply=False)
    assert dry["dry_run"] is True
    assert not (tmp_path / "config" / "feature_flags.py").exists()

    # Apply migration
    res1 = apply_migration(plan, tmp_path, apply=True)
    assert res1["applied"] is True
    migrated_views = views_file.read_text(encoding="utf-8")
    assert "# Greeting: café 🚀" in migrated_views
    assert "# Inline comment must stay" in migrated_views
    assert 'is_flag_enabled("enable_new_checkout", setting_name="ENABLE_NEW_CHECKOUT")' in migrated_views

    # Idempotency check
    res2 = apply_migration(plan, tmp_path, apply=True)
    assert res2["modified_files"] == []
    assert res2["created_files"] == []

    # Offline fallback & @override_settings check using generated feature_flags.py
    if not settings.configured:
        settings.configure(SECRET_KEY="test")
    ff_path = tmp_path / "config" / "feature_flags.py"
    spec = importlib.util.spec_from_file_location("generated_ff", ff_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    assert mod.is_flag_enabled("enable_new_checkout", setting_name="ENABLE_NEW_CHECKOUT") is False
    assert mod.is_flag_enabled("enable_beta_search", setting_name="ENABLE_BETA_SEARCH") is True
    with override_settings(ENABLE_NEW_CHECKOUT=True):
        assert mod.is_flag_enabled("enable_new_checkout", setting_name="ENABLE_NEW_CHECKOUT") is True

    # Rollback check
    restored = rollback_migration(tmp_path)
    assert "removed:config/feature_flags.py" in restored
    assert views_file.read_text(encoding="utf-8") == original_views
    assert settings_file.read_text(encoding="utf-8") == original_settings
