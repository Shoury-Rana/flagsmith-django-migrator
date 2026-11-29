# Supported & Excluded Patterns

## Supported Feature-Switch Patterns (High Confidence)

1. **`os.getenv` boolean expressions** in Django `settings.py`:
   ```python
   ENABLE_NEW_CHECKOUT = os.getenv("ENABLE_NEW_CHECKOUT", "false").lower() == "true"
   ```
   Supported variants: `.lower() == "true"`, `.lower() in ("true", "1", "yes")`, `== "1"`, or direct boolean literal default.

2. **`os.environ.get` boolean expressions** in Django `settings.py`:
   ```python
   ENABLE_BETA_SEARCH = os.environ.get("ENABLE_BETA_SEARCH", "true").lower() == "true"
   ```

3. **`FEATURE_FLAGS` dictionary** in Django `settings.py`:
   ```python
   FEATURE_FLAGS = {
       "DARK_MODE_API": False,
       "NEW_REPORTING": True,
   }
   ```
   Only literal boolean values (`True` / `False`) are eligible for automatic migration.

4. **Application call sites**:
   - `settings.<FLAG_NAME>` (via `from django.conf import settings`)
   - `settings.FEATURE_FLAGS["<KEY>"]`
   - `settings.FEATURE_FLAGS.get("<KEY>", <bool>)`

## Name Normalization

- Django `UPPER_SNAKE_CASE` names normalize to Flagsmith `snake_case`:
  - `ENABLE_NEW_CHECKOUT` -> `enable_new_checkout`
  - `DARK_MODE_API` -> `dark_mode_api`
- If two distinct Django flags normalize to the same Flagsmith key, the scanner flags a **collision** and refuses automatic migration.

## Excluded Patterns (Never Migrated Automatically)

- **Secrets & credentials:** `SECRET_KEY`, `*_API_KEY`, `*_SECRET`, `*_TOKEN`, `*_PASSWORD`, `AUTH_*`
- **Infrastructure & Django core:** `DEBUG`, `TESTING`, `ALLOWED_HOSTS`, `DATABASE_*`, `DB_*`, `REDIS_*`, `CACHE_*`, `AWS_*`, `STRIPE_*`, `*_HOST`, `*_PORT`, `*_URL`
- **Non-boolean or dynamic expressions:** Dynamic env var names, dynamic dict keys, non-boolean defaults, or expressions whose default cannot be statically evaluated.

## Confidence Classification

- `high`: Supported boolean pattern, unambiguous literal default, non-secret name, known usages. Eligible for automatic migration.
- `medium`: Likely feature switch with partial ambiguity (e.g., unusual comparison). Reported for manual review.
- `low`: Ambiguous or unsupported pattern. Never modified automatically.
