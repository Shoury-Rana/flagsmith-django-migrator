# Legacy Django Demo App

Minimal Django application used to verify and demonstrate `flagsmith-django-migrator`.

## Legacy Feature Switches
1. `ENABLE_NEW_CHECKOUT` (`os.getenv`, default `False`, used in 2 views -> `create`)
2. `ENABLE_BETA_SEARCH` (`os.environ.get`, default `True`, used in 1 view -> `reuse`)
3. `FEATURE_FLAGS["DARK_MODE_API"]` (`dict` literal `False` -> `create`)

## Excluded Non-Feature Settings
- `SECRET_KEY`, `DEBUG`, `DATABASE_URL`, `STRIPE_API_KEY`
