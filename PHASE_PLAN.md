# Build Plan: `flagsmith-django-migrator`

## Phase Overview

| Phase | Scope | Status | Verification Gate |
|---|---|---|---|
| **Phase 1** | Skill Scaffold, `SKILL.md`, Reference Docs, `LICENSE`, `.gitignore`, `README.md` | `done` | `skills-ref validate ./flagsmith-django-migrator` passes; `SKILL.md` < 250 lines (68 lines) |
| **Phase 2** | `scripts/scan_django_flags.py`, `scripts/validate_plan.py`, `tests/test_scanner.py`, `tests/test_plan.py`, `tests/test_safety.py` | `done` | `pytest tests/test_scanner.py tests/test_plan.py tests/test_safety.py` (15 passed) |
| **Phase 3** | `scripts/provision_flags.py`, `scripts/apply_migration.py`, `scripts/generate_report.py`, `tests/test_migration.py` | `done` | `pytest tests/` (17 passed: comment/Unicode preservation, idempotency, offline fallback, `@override_settings`, rollback) |
| **Phase 4** | `demo/legacy-django-app/` & End-to-End Integration against Flagsmith Cloud `Development` (on temp copy) | `done` | Legacy `pytest` (4 passed); migrated temp copy `pytest` (4 passed); `demo/` clean |
| **Phase 5** | Cold-Start Audit & Token Telemetry in fresh agent session | `in_progress` | Fresh session completes workflow end-to-end against Flagsmith Cloud; real input/output tokens recorded |
| **Phase 6** | Final `README.md` polish, token telemetry table, demo script & submission check | `pending` | `skills-ref validate .` and `pytest tests/` pass cleanly |

## Phase 1 Discoveries (Verified Locally)
- **Installed Runtime:** Python `3.13.5` (system) / `3.15.2` (`.venv` via `uv`), `Django 6.1.3`, `flagsmith 6.7.0`, Go `flagsmith` CLI `v2.0.0`.
- **`DefaultFlag` Signature:** `DefaultFlag(enabled: bool, value: Union[str, int, float, bool, None], is_default: bool = True)` — does **not** accept `feature_name` kwarg.
- **Go CLI v2 `feature create --enabled`:** Documented as enabling everywhere; therefore `provision_flags.py` MUST omit `--enabled` on `feature create` and use `flagsmith flag update <feature> --enable|--disable` on the Development environment only.
- **Note on `PATH`:** `flagsmith.exe` is at `C:\Users\SHOURY\.local\bin\flagsmith.exe`.
