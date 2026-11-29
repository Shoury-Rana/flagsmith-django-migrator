# Django SDK Integration Reference (`flagsmith` Python SDK v6.7+)

## Verified SDK Signatures

- `Flagsmith(environment_key=..., enable_local_evaluation=True, request_timeout_seconds=10, default_flag_handler=...)`
- `DefaultFlag(enabled: bool, value: Union[str, int, float, bool, None], is_default: bool = True)`
  - **Note:** `DefaultFlag` does **not** accept a `feature_name` keyword argument.

## Required Integration Pattern (`<project_pkg>/feature_flags.py`)

1. **Lazy Singleton (`@functools.lru_cache(maxsize=1)`):**
   - Never instantiate `Flagsmith(...)` at module import time. That would crash `manage.py makemigrations`, `collectstatic`, or offline `pytest` runs when `FLAGSMITH_SERVER_SIDE_ENVIRONMENT_KEY` is unset.
2. **Local Evaluation & Fallback Handler:**
   - Enable `enable_local_evaluation=True` when `FLAGSMITH_SERVER_SIDE_ENVIRONMENT_KEY` is present so feature checks evaluate locally without per-request HTTP calls.
   - Pass `default_flag_handler` returning `DefaultFlag(enabled=LEGACY_DEFAULTS.get(feature_name, False), value=None)` so original Django defaults are preserved if Flagsmith is unreachable.
   - If `FLAGSMITH_SERVER_SIDE_ENVIRONMENT_KEY` is empty/unset, return `LEGACY_DEFAULTS[flag_key]` directly without network calls.
3. **Django `@override_settings(...)` Test Compatibility:**
   - `is_flag_enabled(flag_key: str, *, setting_name: str | None = None, default: bool = False) -> bool` checks `if setting_name and hasattr(settings, setting_name): return bool(getattr(settings, setting_name))` **first**.
   - Migrated switch definitions in `settings.py` are commented out by `apply_migration.py`. At normal runtime `hasattr(settings, setting_name)` is `False` (so Flagsmith evaluates the flag); inside `@override_settings(ENABLE_NEW_CHECKOUT=True)` tests, Django temporarily injects the attribute so existing tests pass unchanged.
