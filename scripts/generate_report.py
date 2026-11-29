#!/usr/bin/env python3
"""Generate MIGRATION_REPORT.md from migration_plan.json."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_TEMPLATE = Path(__file__).resolve().parent.parent / "assets" / "migration-report-template.md"


def generate_report(
    plan: dict[str, Any],
    *,
    root: Path,
    template_path: Path = DEFAULT_TEMPLATE,
    verification_summary: str = "Not run",
) -> str:
    """Render MIGRATION_REPORT.md from template and migration_plan.json."""
    template = template_path.read_text(encoding="utf-8")
    candidates = plan.get("candidates", [])

    migrated = [c for c in candidates if c.get("action") in {"create", "reuse"}]
    reused = [c for c in candidates if c.get("action") == "reuse"]
    conflicts = [c for c in candidates if c.get("action") == "conflict"]
    skipped = [
        *plan.get("manual_review", []),
        *plan.get("excluded", []),
        *[c for c in candidates if c.get("action") == "skip"],
    ]

    if migrated:
        m_rows = ["| Setting | Flagsmith Key | Default | Action | Usages |", "|---|---|---|---|---|"]
        for c in migrated:
            m_rows.append(
                f"| `{c['name']}` | `{c['flagsmith_key']}` | `{c['default']}` | `{c.get('action', 'create')}` | {len(c.get('usages', []))} |"
            )
        migrated_table = "\n".join(m_rows)
    else:
        migrated_table = "_None_"

    if skipped:
        s_rows = ["| Name | Reason |", "|---|---|"]
        for item in skipped:
            reason = item.get("reason") or item.get("conflict_reason") or "skipped"
            s_rows.append(f"| `{item.get('name', 'unknown')}` | `{reason}` |")
        skipped_table = "\n".join(s_rows)
    else:
        skipped_table = "_None_"

    mod_files = sorted(
        {
            *(c["definition"]["file"] for c in migrated if "definition" in c),
            *(u["file"] for c in migrated for u in c.get("usages", [])),
            f"{plan.get('project_pkg', 'config')}/feature_flags.py",
        }
    )
    modified_files_md = "\n".join(f"- `{f}`" for f in mod_files) if mod_files else "_None_"

    fs_meta = plan.get("flagsmith", {})
    return template.format(
        repo_root=str(root),
        project=fs_meta.get("project", "unknown"),
        environment=fs_meta.get("environment", "unknown"),
        timestamp=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        migrated_count=len(migrated),
        reused_count=len(reused),
        skipped_count=len(skipped),
        conflict_count=len(conflicts),
        migrated_table=migrated_table,
        skipped_table=skipped_table,
        modified_files=modified_files_md,
        verification_results=verification_summary,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate MIGRATION_REPORT.md.")
    parser.add_argument("--plan", type=Path, default=Path("migration_plan.json"))
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--output", type=Path, default=Path("MIGRATION_REPORT.md"))
    parser.add_argument("--verification", type=str, default="Passed")
    args = parser.parse_args()

    plan = json.loads(args.plan.read_text(encoding="utf-8"))
    report = generate_report(plan, root=args.root, verification_summary=args.verification)
    args.output.write_text(report, encoding="utf-8")
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
