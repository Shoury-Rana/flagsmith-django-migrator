"""Unit tests for scripts/validate_plan.py."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from validate_plan import validate_plan  # noqa: E402


def _mock_runner(
    *,
    env_name: str = "Development",
    features: list[dict] | None = None,
    flags: list[dict] | None = None,
):
    features = features or []
    flags = flags or []

    def _run(cmd: list[str]) -> tuple[int, str, str]:
        joined = " ".join(cmd)
        if "auth status" in joined:
            return 0, json.dumps({"authenticated": True, "source": "session"}), ""
        if "config" in joined:
            return 0, json.dumps({"project": "django-demo", "environment": env_name, "api_url": "https://api.flagsmith.com"}), ""
        if "feature list" in joined:
            return 0, json.dumps(features), ""
        if "flag list" in joined:
            return 0, json.dumps(flags), ""
        return 1, "", f"unexpected command: {joined}"

    return _run


def test_validate_plan_classifies_create_reuse_and_conflict() -> None:
    plan = {
        "collisions": {},
        "candidates": [
            {"name": "ENABLE_NEW_CHECKOUT", "flagsmith_key": "enable_new_checkout", "default": False, "confidence": "high"},
            {"name": "ENABLE_BETA_SEARCH", "flagsmith_key": "enable_beta_search", "default": True, "confidence": "high"},
            {"name": "ENABLE_CONFLICT", "flagsmith_key": "enable_conflict", "default": True, "confidence": "high"},
            {"name": "ENABLE_ARCHIVED", "flagsmith_key": "enable_archived", "default": False, "confidence": "high"},
        ],
    }
    runner = _mock_runner(
        features=[
            {"id": 1, "name": "enable_beta_search", "default_enabled": False, "is_archived": False},
            {"id": 2, "name": "enable_conflict", "default_enabled": False, "is_archived": False},
            {"id": 3, "name": "enable_archived", "default_enabled": False, "is_archived": True},
        ],
        flags=[
            {"feature": "enable_beta_search", "enabled": True},
            {"feature": "enable_conflict", "enabled": False},
            {"feature": "enable_archived", "enabled": False},
        ],
    )

    result = validate_plan(plan, runner=runner)
    actions = {c["flagsmith_key"]: c["action"] for c in result["candidates"]}
    assert actions == {
        "enable_new_checkout": "create",
        "enable_beta_search": "reuse",
        "enable_conflict": "conflict",
        "enable_archived": "conflict",
    }
