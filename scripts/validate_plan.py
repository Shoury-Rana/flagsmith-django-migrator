#!/usr/bin/env python3
"""Validate migration_plan.json against Flagsmith CLI v2 context and remote state."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Callable

PROD_ENV_PATTERN = re.compile(r"(^|[-_\s])(prod|production|live)([-_\s]|$)", re.IGNORECASE)

Runner = Callable[[list[str]], tuple[int, str, str]]


def find_flagsmith_binary() -> str:
    """Resolve the Go flagsmith CLI binary path."""
    found = shutil.which("flagsmith")
    if found:
        return found
    win_local = Path.home() / ".local" / "bin" / "flagsmith.exe"
    if win_local.exists():
        return str(win_local)
    return "flagsmith"


def default_runner(cmd: list[str]) -> tuple[int, str, str]:
    """Execute a CLI command and return (returncode, stdout, stderr)."""
    binary = find_flagsmith_binary() if cmd and cmd[0] == "flagsmith" else cmd[0]
    proc = subprocess.run(
        [binary, *cmd[1:]],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return proc.returncode, proc.stdout, proc.stderr


def is_production_env(env_name: str | None) -> bool:
    """Return True if environment name is empty, ambiguous, or production-like."""
    if not env_name or not env_name.strip():
        return True
    return bool(PROD_ENV_PATTERN.search(env_name.strip()))


def _run_json(runner: Runner, cmd: list[str]) -> Any:
    code, out, err = runner(cmd)
    if code != 0:
        raise RuntimeError(f"Command failed ({' '.join(cmd)}): {err.strip() or out.strip()}")
    try:
        return json.loads(out)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Invalid JSON from {' '.join(cmd)}: {exc}") from exc


def validate_plan(
    plan: dict[str, Any],
    runner: Runner = default_runner,
    config_path: Path | None = None,
) -> dict[str, Any]:
    """Enrich migration_plan.json with Flagsmith environment safety & feature actions."""
    if plan.get("collisions"):
        raise RuntimeError(f"Normalization collisions detected: {plan['collisions']}")

    base_flags = ["--config-path", str(config_path)] if config_path else []

    auth = _run_json(runner, ["flagsmith", *base_flags, "auth", "status", "--json", "--jq", "{authenticated: (.user != null or .source != null), source: .source}"])
    if not auth.get("authenticated", True):
        raise RuntimeError("Flagsmith CLI is not authenticated. Run `flagsmith login` first.")

    cfg = _run_json(
        runner,
        ["flagsmith", *base_flags, "config", "--json", "--jq", "{project: .project, environment: .environment, api_url: .api_url}"],
    )
    env_name = cfg.get("environment")
    if isinstance(env_name, dict):
        env_name = env_name.get("name")
    project_name = cfg.get("project")
    if isinstance(project_name, dict):
        project_name = project_name.get("name")

    if is_production_env(env_name):
        raise PermissionError(
            f"Safety block: target environment '{env_name}' is production/live or ambiguous. "
            "Automatic migrations are restricted to Development environments only."
        )

    remote_features = _run_json(
        runner,
        [
            "flagsmith",
            *base_flags,
            "feature",
            "list",
            "--include-archived",
            "--json",
            "--jq",
            "[.[] | {id, name, default_enabled, is_archived}]",
        ],
    )
    remote_flags = _run_json(
        runner,
        [
            "flagsmith",
            *base_flags,
            "flag",
            "list",
            "--json",
            "--jq",
            "[.[] | {feature: .feature.name, enabled}]",
        ],
    )

    feature_by_name = {f["name"]: f for f in remote_features if isinstance(f, dict) and "name" in f}
    flag_by_name = {f["feature"]: f for f in remote_flags if isinstance(f, dict) and "feature" in f}

    for cand in plan.get("candidates", []):
        if cand.get("confidence") != "high":
            cand["action"] = "skip"
            continue
        fkey = cand["flagsmith_key"]
        if fkey not in feature_by_name:
            cand["action"] = "create"
            cand["remote_state"] = None
            continue

        feat = feature_by_name[fkey]
        if feat.get("is_archived"):
            cand["action"] = "conflict"
            cand["conflict_reason"] = "archived_in_flagsmith"
            continue

        env_flag = flag_by_name.get(fkey)
        remote_enabled = bool(env_flag.get("enabled")) if env_flag else bool(feat.get("default_enabled"))
        cand["remote_state"] = {"enabled": remote_enabled}
        if remote_enabled != cand["default"]:
            cand["action"] = "conflict"
            cand["conflict_reason"] = f"remote_enabled={remote_enabled}_vs_default={cand['default']}"
        else:
            cand["action"] = "reuse"

    plan["flagsmith"] = {
        "project": project_name,
        "environment": env_name,
        "api_url": cfg.get("api_url"),
    }
    return plan


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate migration_plan.json against Flagsmith CLI.")
    parser.add_argument("--plan", type=Path, default=Path("migration_plan.json"))
    parser.add_argument("--output", type=Path, default=Path("migration_plan.json"))
    parser.add_argument("--config-path", type=Path, default=None)
    args = parser.parse_args()

    plan = json.loads(args.plan.read_text(encoding="utf-8"))
    validated = validate_plan(plan, config_path=args.config_path)
    args.output.write_text(json.dumps(validated, indent=2), encoding="utf-8")

    counts: dict[str, int] = {}
    for c in validated.get("candidates", []):
        act = c.get("action", "unknown")
        counts[act] = counts.get(act, 0) + 1
    print(json.dumps({"environment": validated["flagsmith"]["environment"], "actions": counts}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
