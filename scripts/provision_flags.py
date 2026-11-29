#!/usr/bin/env python3
"""Provision approved Flagsmith features in Development environment only."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from validate_plan import Runner, default_runner, is_production_env


def provision_flags(
    plan: dict[str, Any],
    *,
    apply: bool = False,
    runner: Runner = default_runner,
    config_path: Path | None = None,
) -> dict[str, Any]:
    """Provision 'create' flags in Flagsmith Development environment and verify state."""
    base_flags = ["--config-path", str(config_path)] if config_path else []

    cfg_code, cfg_out, cfg_err = runner(
        ["flagsmith", *base_flags, "config", "--json", "--jq", "{project: .project, environment: .environment}"]
    )
    if cfg_code != 0:
        raise RuntimeError(f"Failed to read Flagsmith config: {cfg_err.strip() or cfg_out.strip()}")
    cfg = json.loads(cfg_out)
    env_name = cfg.get("environment")
    if isinstance(env_name, dict):
        env_name = env_name.get("name")
    if is_production_env(env_name):
        raise PermissionError(f"Safety block: refusing to provision in '{env_name}' environment.")

    results: list[dict[str, Any]] = []
    for cand in plan.get("candidates", []):
        action = cand.get("action")
        fkey = cand["flagsmith_key"]
        default_val = bool(cand["default"])

        if action != "create":
            results.append({"flagsmith_key": fkey, "action": action or "skip", "status": "unchanged"})
            continue

        if not apply:
            results.append({
                "flagsmith_key": fkey,
                "action": "create",
                "target_enabled": default_val,
                "status": "dry_run",
            })
            continue

        # 1. Create feature disabled by default (never pass --enabled)
        create_cmd = [
            "flagsmith",
            *base_flags,
            "feature",
            "create",
            fkey,
            "--description",
            f"Migrated from Django settings.{cand['name']}",
            "--json",
            "--jq",
            "{id, name}",
        ]
        c_code, c_out, c_err = runner(create_cmd)
        if c_code != 0:
            raise RuntimeError(f"Failed to create feature '{fkey}': {c_err.strip() or c_out.strip()}")

        # 2. Set Development environment state to match original Django default
        toggle_flag = "--enable" if default_val else "--disable"
        u_code, u_out, u_err = runner(
            ["flagsmith", *base_flags, "flag", "update", fkey, toggle_flag]
        )
        if u_code != 0:
            raise RuntimeError(f"Failed to update flag '{fkey}': {u_err.strip() or u_out.strip()}")

        # 3. Verify resolved state via evaluate
        e_code, e_out, e_err = runner(
            ["flagsmith", *base_flags, "evaluate", fkey, "--json", "--jq", "{enabled, value}"]
        )
        if e_code != 0:
            raise RuntimeError(f"Failed to verify flag '{fkey}': {e_err.strip() or e_out.strip()}")
        eval_data = json.loads(e_out)
        if bool(eval_data.get("enabled")) != default_val:
            raise RuntimeError(
                f"Verification mismatch for '{fkey}': expected enabled={default_val}, got {eval_data}"
            )

        results.append({
            "flagsmith_key": fkey,
            "action": "create",
            "status": "provisioned",
            "verified_enabled": bool(eval_data.get("enabled")),
        })

    return {"environment": env_name, "applied": apply, "results": results}


def main() -> int:
    parser = argparse.ArgumentParser(description="Provision Flagsmith features for Development.")
    parser.add_argument("--plan", type=Path, default=Path("migration_plan.json"))
    parser.add_argument("--config-path", type=Path, default=None)
    parser.add_argument("--apply", action="store_true", help="Execute Flagsmith CLI mutations")
    args = parser.parse_args()

    plan = json.loads(args.plan.read_text(encoding="utf-8"))
    summary = provision_flags(plan, apply=args.apply, config_path=args.config_path)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
