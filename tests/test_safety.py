"""Safety guardrail tests for production refusal and ambiguous environments."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from validate_plan import is_production_env, validate_plan  # noqa: E402


@pytest.mark.parametrize("env", ["Production", "production", "prod", "prod-us", "live", "", None])
def test_is_production_env_blocks_unsafe_names(env: str | None) -> None:
    assert is_production_env(env) is True


@pytest.mark.parametrize("env", ["Development", "dev", "staging", "local-dev"])
def test_is_production_env_allows_non_prod(env: str) -> None:
    assert is_production_env(env) is False


def test_validate_plan_refuses_production_environment() -> None:
    def _prod_runner(cmd: list[str]) -> tuple[int, str, str]:
        joined = " ".join(cmd)
        if "auth status" in joined:
            return 0, json.dumps({"authenticated": True}), ""
        if "config" in joined:
            return 0, json.dumps({"project": "demo", "environment": "Production", "api_url": "https://api.flagsmith.com"}), ""
        return 1, "", "should not reach feature list"

    with pytest.raises(PermissionError, match="Safety block"):
        validate_plan({"collisions": {}, "candidates": []}, runner=_prod_runner)
