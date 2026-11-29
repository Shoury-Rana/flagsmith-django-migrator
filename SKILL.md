---
name: flagsmith-django-migrator
description: Migrates environment-variable-based feature switches and Django settings-based boolean feature flags to Flagsmith. Use when modernizing a Django backend, replacing legacy os.getenv/os.environ.get or FEATURE_FLAGS toggles, or moving a Django project to centralized Flagsmith feature management.
---

# Flagsmith Django Migrator

Safely migrate legacy Django boolean feature switches (`os.getenv`, `os.environ.get`, `FEATURE_FLAGS` dicts) to **Flagsmith** using deterministic Python AST scripts, the Go `flagsmith` CLI v2, and the `flagsmith` Python SDK.

> **Token & Safety Rules:**
> - **Never** dump raw unfiltered `--json` from `flagsmith` CLI—always pair `--json` with a minimal `--jq` filter.
> - **Never** read or rewrite entire Django files through LLM tokens when `scripts/*.py` can do it deterministically.
> - **Development only:** Hard-abort on `prod`, `production`, `live`, or ambiguous environments.
> - **Never** commit, push, or run destructive Git commands (`git checkout -- .`, `git reset --hard`).

## Workflow

### 1. Scan & Build Inventory
Run the AST scanner on the target Django repository (do not read the whole repo into context):
```bash
python scripts/scan_django_flags.py --root <target-repo> --output migration_plan.json
```
- Discovers high-confidence boolean switches and all `settings.<FLAG>` / `settings.FEATURE_FLAGS[...]` usages.
- Automatically excludes secrets/infra (`SECRET_KEY`, `DEBUG`, `DATABASE_*`, `*_API_KEY`, `*_TOKEN`, etc.).
- For pattern details, read [supported-patterns.md](references/supported-patterns.md).

### 2. Validate Environment & Remote Flagsmith State
Inspect active CLI context and existing Flagsmith features with compact `--jq` projections:
```bash
python scripts/validate_plan.py --plan migration_plan.json --output migration_plan.json
```
- Verifies `flagsmith auth status --json`, `flagsmith config --json`, `flagsmith feature list --json --jq`, and `flagsmith flag list --json --jq`.
- Hard-fails if the active environment is `production`, `prod`, `live`, or ambiguous.
- Classifies each flag as `create`, `reuse`, or `conflict`.
- For CLI command details, read [flagsmith-cli.md](references/flagsmith-cli.md).

### 3. Human Approval Gate 1 (Provisioning & Refactor)
Present a concise Markdown table to the user showing:
- Original setting name & normalized Flagsmith `snake_case` key
- Original boolean default & action (`create` / `reuse` / `skip`)
- Target Flagsmith project & Development environment
- Affected files & line numbers

**STOP and wait for explicit `[y/N]` user approval.** Do not mutate Flagsmith or source files without approval.

### 4. Provision Flagsmith & Apply Surgical AST Migration
After approval:
1. Provision missing features **disabled by default**, then enable/disable in **Development only** to match original defaults:
   ```bash
   python scripts/provision_flags.py --plan migration_plan.json --apply
   ```
2. Apply surgical UTF-8 byte-span replacements and generate `<project_pkg>/feature_flags.py`:
   ```bash
   python scripts/apply_migration.py --plan migration_plan.json --root <target-repo> --apply
   ```
   - Preserves comments, formatting, original defaults (`LEGACY_DEFAULTS`), offline fallback, and `@override_settings(...)` test compatibility.
   - For SDK & safety details, read [django-sdk-integration.md](references/django-sdk-integration.md) and [migration-safety.md](references/migration-safety.md).

### 5. Verify Behaviour & Tests
Run verification checks on the migrated Django repository:
- Run the project's test suite (`pytest` / `python manage.py test`), verifying both offline fallback (no `FLAGSMITH_SERVER_SIDE_ENVIRONMENT_KEY`) and connected evaluation.
- Run `flagsmith evaluate <flag> --test` (for `True` defaults) or `flagsmith eval <flag> --json --jq '.enabled'` (for `False` defaults).

### 6. Generate Report & Human Approval Gate 2
```bash
python scripts/generate_report.py --plan migration_plan.json --root <target-repo> --output MIGRATION_REPORT.md
```
Show `git diff --stat` and `MIGRATION_REPORT.md`. **STOP and ask for explicit `[y/N]` confirmation** before suggesting or running any optional branch/PR step.
