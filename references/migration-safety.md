# Migration Safety & Rollback Invariants

1. **Development-Only Target:**
   - `validate_plan.py` and `provision_flags.py` hard-fail if the active Flagsmith environment name matches `prod`, `production`, `live`, or cannot be determined unambiguously.
   - No `--allow-prod` bypass is permitted in MVP.
2. **Human Approval Gates:**
   - Gate 1: Explicit `[y/N]` confirmation before provisioning Flagsmith features or modifying source files.
   - Gate 2: Explicit `[y/N]` confirmation before any Git branch/PR action.
3. **Dry-Run Default & Clean Tree:**
   - `provision_flags.py` and `apply_migration.py` default to dry-run mode and require `--apply` to mutate state.
   - `apply_migration.py` verifies a clean Git working tree (or stores per-file snapshots in `.migrator-backups/` for targeted rollback—never `git checkout -- .`).
4. **Surgical UTF-8 Byte-Span Edits:**
   - Source edits use Python `ast` `lineno`/`col_offset`/`end_lineno`/`end_col_offset` converted to UTF-8 byte offsets and applied bottom-to-top.
   - Unrelated comments, blank lines, and formatting are preserved; `ast.parse()` validates syntax after transformation.
5. **Existing Feature Conflict Protection:**
   - If a feature already exists in Flagsmith and is archived or its Development state conflicts with the original Django default, it is marked `conflict` and skipped from automatic mutation.
6. **Secret Hygiene:**
   - Never log, print, or write `FLAGSMITH_API_KEY` or `FLAGSMITH_SERVER_SIDE_ENVIRONMENT_KEY` into `SKILL.md`, `migration_plan.json`, `MIGRATION_REPORT.md`, or committed files.
