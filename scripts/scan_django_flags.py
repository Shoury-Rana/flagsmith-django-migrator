#!/usr/bin/env python3
"""Deterministic AST scanner for legacy Django feature switches."""

from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path
from typing import Any

IGNORED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    "node_modules",
    "migrations",
    ".migrator-backups",
    ".pytest_cache",
}

EXCLUDED_EXACT = {
    "SECRET_KEY",
    "DEBUG",
    "TESTING",
    "ALLOWED_HOSTS",
    "CSRF_TRUSTED_ORIGINS",
    "CORS_ALLOWED_ORIGINS",
    "LANGUAGE_CODE",
    "TIME_ZONE",
    "USE_I18N",
    "USE_TZ",
    "USE_L10N",
    "APPEND_SLASH",
    "ROOT_URLCONF",
    "WSGI_APPLICATION",
    "ASGI_APPLICATION",
    "DEFAULT_AUTO_FIELD",
    "FLAGSMITH_ENVIRONMENT_KEY",
    "FLAGSMITH_SERVER_SIDE_ENVIRONMENT_KEY",
    "FLAGSMITH_API_KEY",
}

EXCLUDED_PREFIXES = (
    "DATABASE_",
    "DB_",
    "REDIS_",
    "CACHE_",
    "AWS_",
    "STRIPE_",
    "SENTRY_",
    "EMAIL_",
    "SMTP_",
    "CELERY_",
    "DJANGO_",
)

EXCLUDED_SUFFIXES = (
    "_API_KEY",
    "_SECRET",
    "_TOKEN",
    "_PASSWORD",
    "_PASS",
    "_HOST",
    "_PORT",
    "_URL",
    "_URI",
    "_DSN",
    "_KEY",
)

TRUTHY_STRINGS = {"true", "1", "yes", "on"}
FALSY_STRINGS = {"false", "0", "no", "off", ""}


def is_excluded_name(name: str) -> str | None:
    """Return exclusion reason if variable name is non-feature config or secret."""
    upper = name.upper()
    if upper in EXCLUDED_EXACT:
        return f"excluded_exact:{upper}"
    for prefix in EXCLUDED_PREFIXES:
        if upper.startswith(prefix):
            return f"excluded_prefix:{prefix}"
    for suffix in EXCLUDED_SUFFIXES:
        if upper.endswith(suffix):
            return f"excluded_suffix:{suffix}"
    return None


def _const_str(node: ast.AST) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def _const_bool(node: ast.AST) -> bool | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, bool):
        return node.value
    return None


def _extract_env_call(node: ast.AST) -> tuple[str, str, str | bool | None] | None:
    """Match os.getenv(var, default) or os.environ.get(var, default)."""
    if not isinstance(node, ast.Call):
        return None
    func = node.func
    pattern: str | None = None
    if (
        isinstance(func, ast.Attribute)
        and func.attr == "getenv"
        and isinstance(func.value, ast.Name)
        and func.value.id == "os"
    ):
        pattern = "os_getenv_boolean"
    elif (
        isinstance(func, ast.Attribute)
        and func.attr == "get"
        and isinstance(func.value, ast.Attribute)
        and func.value.attr == "environ"
        and isinstance(func.value.value, ast.Name)
        and func.value.value.id == "os"
    ):
        pattern = "os_environ_get_boolean"

    if pattern is None or not node.args:
        return None
    env_var = _const_str(node.args[0])
    if env_var is None:
        return None

    default_val: str | bool | None = None
    if len(node.args) >= 2:
        arg1 = node.args[1]
        if isinstance(arg1, ast.Constant) and isinstance(arg1.value, (str, bool)):
            default_val = arg1.value
    else:
        for kw in node.keywords:
            if kw.arg == "default" and isinstance(kw.value, ast.Constant):
                if isinstance(kw.value.value, (str, bool)):
                    default_val = kw.value.value
    return pattern, env_var, default_val


def _parse_bool_env_expr(node: ast.AST) -> tuple[str, str, bool] | None:
    """Parse boolean expressions built around os.getenv / os.environ.get."""
    # Pattern 1: <env_call>[.lower()] == "true" / "1" or in ("true", "1", "yes")
    if isinstance(node, ast.Compare) and len(node.ops) == 1 and len(node.comparators) == 1:
        left = node.left
        op = node.ops[0]
        right = node.comparators[0]

        # Strip optional .lower() / .strip()
        if (
            isinstance(left, ast.Call)
            and isinstance(left.func, ast.Attribute)
            and left.func.attr in {"lower", "strip"}
            and not left.args
        ):
            left = left.func.value

        env_info = _extract_env_call(left)
        if env_info is None:
            return None
        pattern, env_var, raw_default = env_info
        default_str = str(raw_default).strip().lower() if raw_default is not None else ""

        if isinstance(op, ast.Eq):
            target = _const_str(right)
            if target is not None and target.strip().lower() in TRUTHY_STRINGS:
                return pattern, env_var, default_str in TRUTHY_STRINGS
        elif isinstance(op, ast.In) and isinstance(right, (ast.Tuple, ast.List, ast.Set)):
            items = {_const_str(elt).strip().lower() for elt in right.elts if _const_str(elt) is not None}
            if items and items <= TRUTHY_STRINGS:
                return pattern, env_var, default_str in items

    # Pattern 2: bool(os.getenv(...)) with literal default
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "bool"
        and len(node.args) == 1
    ):
        env_info = _extract_env_call(node.args[0])
        if env_info is not None:
            pattern, env_var, raw_default = env_info
            if isinstance(raw_default, bool):
                return pattern, env_var, raw_default
            if isinstance(raw_default, str):
                return pattern, env_var, raw_default.strip().lower() in TRUTHY_STRINGS

    # Pattern 3: Direct os.environ.get("X", False) where default is literal bool
    env_info = _extract_env_call(node)
    if env_info is not None:
        pattern, env_var, raw_default = env_info
        if isinstance(raw_default, bool):
            return pattern, env_var, raw_default

    return None


def _span_dict(file_rel: str, node: ast.AST) -> dict[str, Any]:
    return {
        "file": file_rel,
        "line": node.lineno,
        "col": node.col_offset,
        "end_line": node.end_lineno,
        "end_col": node.end_col_offset,
    }


def _iter_python_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for path in sorted(root.rglob("*.py")):
        if any(part in IGNORED_DIRS for part in path.relative_to(root).parts):
            continue
        files.append(path)
    return files


def _find_settings_files(root: Path, py_files: list[Path]) -> list[Path]:
    settings_files = [
        p for p in py_files if p.name == "settings.py" or "settings" in p.relative_to(root).parts
    ]
    return settings_files


def _detect_project_pkg(root: Path, settings_files: list[Path]) -> str:
    if settings_files:
        rel_parts = settings_files[0].relative_to(root).parts
        if len(rel_parts) >= 2:
            return rel_parts[0]
    for p in root.iterdir():
        if p.is_dir() and (p / "__init__.py").exists() and p.name not in IGNORED_DIRS:
            return p.name
    return "config"


def scan_repository(root: Path) -> dict[str, Any]:
    """Scan a Django repository for legacy boolean feature switches."""
    root = root.resolve()
    py_files = _iter_python_files(root)
    settings_files = _find_settings_files(root, py_files)
    project_pkg = _detect_project_pkg(root, settings_files)

    candidates: dict[str, dict[str, Any]] = {}
    excluded: list[dict[str, Any]] = []
    manual_review: list[dict[str, Any]] = []
    test_overrides: list[dict[str, Any]] = []

    # 1. Scan settings files for definitions
    for sf in settings_files:
        rel = sf.relative_to(root).as_posix()
        source = sf.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=rel)

        for node in ast.walk(tree):
            if not isinstance(node, ast.Assign) or len(node.targets) != 1:
                continue
            target = node.targets[0]
            if not isinstance(target, ast.Name):
                continue
            name = target.id

            # Case A: FEATURE_FLAGS = {...}
            if name == "FEATURE_FLAGS" and isinstance(node.value, ast.Dict):
                for key_node, val_node in zip(node.value.keys, node.value.values):
                    if key_node is None:
                        continue
                    key_str = _const_str(key_node)
                    val_bool = _const_bool(val_node)
                    if key_str is None:
                        manual_review.append({
                            "name": "FEATURE_FLAGS[<dynamic>]",
                            "reason": "dynamic_dict_key",
                            "file": rel,
                            "line": val_node.lineno,
                        })
                        continue
                    excl_reason = is_excluded_name(key_str)
                    if excl_reason:
                        excluded.append({"name": key_str, "reason": excl_reason, "file": rel, "line": key_node.lineno})
                        continue
                    if val_bool is None:
                        manual_review.append({
                            "name": key_str,
                            "reason": "non_boolean_feature_flag_value",
                            "file": rel,
                            "line": val_node.lineno,
                        })
                        continue
                    candidates[f"FEATURE_FLAGS:{key_str}"] = {
                        "name": key_str,
                        "env_var": None,
                        "flagsmith_key": key_str.lower(),
                        "default": val_bool,
                        "confidence": "high",
                        "pattern": "feature_flags_dict",
                        "definition": _span_dict(rel, node),
                        "entry_span": _span_dict(rel, val_node),
                        "usages": [],
                    }
                continue

            # Case B: os.getenv / os.environ.get boolean assignments
            parsed_env = _parse_bool_env_expr(node.value)
            if parsed_env is not None:
                pattern, env_var, default_bool = parsed_env
                excl_reason = is_excluded_name(name) or is_excluded_name(env_var)
                if excl_reason:
                    excluded.append({"name": name, "reason": excl_reason, "file": rel, "line": node.lineno})
                    continue
                candidates[name] = {
                    "name": name,
                    "env_var": env_var,
                    "flagsmith_key": name.lower(),
                    "default": default_bool,
                    "confidence": "high",
                    "pattern": pattern,
                    "definition": _span_dict(rel, node),
                    "usages": [],
                }
                continue

            # Case C: Any other env var assignment -> record as excluded or manual review
            env_call = _extract_env_call(node.value)
            if env_call is not None:
                _, env_var, _ = env_call
                excl_reason = is_excluded_name(name) or is_excluded_name(env_var)
                if excl_reason:
                    excluded.append({"name": name, "reason": excl_reason, "file": rel, "line": node.lineno})
                elif name.startswith(("ENABLE_", "FEATURE_", "USE_")) or name.endswith("_ENABLED"):
                    manual_review.append({
                        "name": name,
                        "reason": "ambiguous_env_expression",
                        "file": rel,
                        "line": node.lineno,
                    })

    # 2. Scan all Python files for usages and @override_settings
    by_setting_name = {c["name"]: key for key, c in candidates.items() if c["pattern"] != "feature_flags_dict"}
    by_dict_key = {c["name"]: key for key, c in candidates.items() if c["pattern"] == "feature_flags_dict"}

    for pf in py_files:
        if pf in settings_files:
            continue
        rel = pf.relative_to(root).as_posix()
        source = pf.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=rel)

        # Collect local aliases for django.conf.settings
        settings_aliases = {"settings"}
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module == "django.conf":
                for alias in node.names:
                    if alias.name == "settings":
                        settings_aliases.add(alias.asname or alias.name)

        for node in ast.walk(tree):
            # settings.FEATURE_FLAGS["KEY"]
            if (
                isinstance(node, ast.Subscript)
                and isinstance(node.value, ast.Attribute)
                and node.value.attr == "FEATURE_FLAGS"
                and isinstance(node.value.value, ast.Name)
                and node.value.value.id in settings_aliases
            ):
                key_str = _const_str(node.slice)
                if key_str and key_str in by_dict_key:
                    candidates[by_dict_key[key_str]]["usages"].append({
                        **_span_dict(rel, node),
                        "kind": "feature_flags_subscript",
                    })
                elif key_str is None:
                    manual_review.append({
                        "name": "FEATURE_FLAGS[<dynamic>]",
                        "reason": "dynamic_dict_access",
                        "file": rel,
                        "line": node.lineno,
                    })
                continue

            # settings.FEATURE_FLAGS.get("KEY", ...)
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "get"
                and isinstance(node.func.value, ast.Attribute)
                and node.func.value.attr == "FEATURE_FLAGS"
                and isinstance(node.func.value.value, ast.Name)
                and node.func.value.value.id in settings_aliases
                and node.args
            ):
                key_str = _const_str(node.args[0])
                if key_str and key_str in by_dict_key:
                    candidates[by_dict_key[key_str]]["usages"].append({
                        **_span_dict(rel, node),
                        "kind": "feature_flags_get",
                    })
                continue

            # settings.<FLAG>
            if (
                isinstance(node, ast.Attribute)
                and isinstance(node.value, ast.Name)
                and node.value.id in settings_aliases
                and node.attr in by_setting_name
            ):
                candidates[by_setting_name[node.attr]]["usages"].append({
                    **_span_dict(rel, node),
                    "kind": "settings_attribute",
                })
                continue

            # @override_settings(FLAG=...)
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "override_settings"
            ):
                for kw in node.keywords:
                    if kw.arg and kw.arg in by_setting_name:
                        test_overrides.append({
                            "setting_name": kw.arg,
                            "flagsmith_key": kw.arg.lower(),
                            "file": rel,
                            "line": node.lineno,
                        })

    # 3. Detect normalization collisions
    key_counts: dict[str, list[str]] = {}
    for cand in candidates.values():
        key_counts.setdefault(cand["flagsmith_key"], []).append(cand["name"])
    collisions = {k: v for k, v in key_counts.items() if len(v) > 1}
    if collisions:
        for cand in candidates.values():
            if cand["flagsmith_key"] in collisions:
                cand["confidence"] = "low"
                cand["collision"] = True

    return {
        "repo_root": str(root),
        "project_pkg": project_pkg,
        "settings_files": [p.relative_to(root).as_posix() for p in settings_files],
        "candidates": list(candidates.values()),
        "manual_review": manual_review,
        "excluded": excluded,
        "test_overrides": test_overrides,
        "collisions": collisions,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Scan Django repo for legacy feature flags.")
    parser.add_argument("--root", type=Path, default=Path("."), help="Target Django repo root")
    parser.add_argument("--output", type=Path, default=Path("migration_plan.json"), help="Output JSON path")
    args = parser.parse_args()

    plan = scan_repository(args.root)
    args.output.write_text(json.dumps(plan, indent=2), encoding="utf-8")
    summary = {
        "candidates": len(plan["candidates"]),
        "manual_review": len(plan["manual_review"]),
        "excluded": len(plan["excluded"]),
        "collisions": len(plan["collisions"]),
    }
    print(json.dumps(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
