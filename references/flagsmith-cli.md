# Flagsmith Go CLI v2 Reference

All commands target the official Go CLI (`flagsmith` v2.0.0+), **not** the deprecated `@flagsmith/cli` npm package.

## Token-Efficient Read Commands

Always pair `--json` with `--jq` so only required fields enter context:

```bash
# Check authentication and active identity/org
flagsmith auth status --json --jq '{user: .user.email, source: .source}'

# Inspect resolved project & environment binding
flagsmith config --json --jq '{project: .project, environment: .environment, api_url: .api_url}'

# List environments in the active project
flagsmith environment list --json --jq '[.[] | {id, name}]'

# List project features (compact)
flagsmith feature list --include-archived --json --jq '[.[] | {id, name, default_enabled, is_archived}]'

# List flag states in the current environment
flagsmith flag list --json --jq '[.[] | {feature: .feature.name, enabled, value}]'

# Evaluate resolved SDK flags
flagsmith evaluate <feature_name> --json --jq '{enabled, value}'
flagsmith evaluate <feature_name> --test   # Exits non-zero if disabled
```

## Safe Provisioning Commands (Development Only)

> **Critical Safety Rule:** Never pass `--enabled` to `flagsmith feature create` because `--enabled` enables the feature across **all** environments (including Production).

1. Create missing feature **disabled by default**:
   ```bash
   flagsmith feature create <snake_case_name> --description "Migrated from Django settings.<ORIGINAL_NAME>"
   ```
2. Set state **only in the bound Development environment**:
   ```bash
   flagsmith flag update <snake_case_name> --enable    # if original default was True
   flagsmith flag update <snake_case_name> --disable   # if original default was False
   ```
3. Verify resolved state:
   ```bash
   flagsmith evaluate <snake_case_name> --json --jq '{enabled, value}'
   ```

## Credential Separation

- **CLI / Provisioning (`FLAGSMITH_API_KEY` or `flagsmith login`):** Organisation Admin API credential used **only** by the developer/CLI during migration. **Never** write this into Django `settings.py` or `.env`.
- **Django Runtime SDK (`FLAGSMITH_SERVER_SIDE_ENVIRONMENT_KEY`):** Server-side environment SDK key (`ser.*`), created via `flagsmith environment key create Development --name <label>` and stored only in an ignored local `.env`.
