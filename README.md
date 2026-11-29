# `flagsmith-django-migrator`

A spec-compliant **Agent Skill** ([agentskills.io](https://agentskills.io)) and deterministic Python AST toolkit for **Track 04 (Flagsmith Agent Skills)** of the WeMakeDevs Flagsmith Hackathon.

It enables any compatible coding agent to safely migrate legacy environment-variable and `settings.py`-based boolean feature switches in a Django codebase to **Flagsmith**, while preserving original defaults, comments, formatting, and `@override_settings(...)` test behavior.

---

## How Flagsmith Is Used

`flagsmith-django-migrator` integrates with both the **Flagsmith Go CLI v2** and the **Flagsmith Python Server-Side SDK**:

### 1. Flagsmith Go CLI v2 (Discovery, Safety & Provisioning)
All CLI read operations use `--json` paired with tight `--jq` projections to minimize LLM context usage:
- **Context & Auth:** `flagsmith auth status --json --jq ...` and `flagsmith config --json --jq ...` verify authentication and the active project/environment.
- **Production Safety Guardrail:** `scripts/validate_plan.py` inspects the active environment and hard-blocks `prod`, `production`, `live`, or ambiguous environments.
- **Remote Inspection:** `flagsmith feature list --include-archived --json --jq ...` and `flagsmith flag list --json --jq ...` classify each discovered switch as `create`, `reuse`, or `conflict`.
- **Development-Only Provisioning:** `scripts/provision_flags.py` creates missing features **disabled by default** (`flagsmith feature create <name> --description ...` — never `--enabled`, which enables across all environments), toggles only the bound `Development` environment (`flagsmith flag update <name> --enable|--disable`) to match the original Django default, and verifies the resolved state with `flagsmith evaluate <name> --json --jq ...`.

### 2. Flagsmith Python SDK (Runtime Evaluation & Fallback)
`scripts/apply_migration.py` generates `<project_pkg>/feature_flags.py` using the official `flagsmith` Python SDK:
- **Lazy Cached Client:** Uses `@functools.lru_cache(maxsize=1)` so `manage.py makemigrations`, `collectstatic`, and offline `pytest` runs never fail when `FLAGSMITH_SERVER_SIDE_ENVIRONMENT_KEY` is unset.
- **Local Evaluation & Default Handler:** Initializes `Flagsmith(environment_key=..., enable_local_evaluation=True, request_timeout_seconds=5, default_flag_handler=...)` using `DefaultFlag(enabled=LEGACY_DEFAULTS.get(feature_name, False), value=None)`.
- **Offline Fallback & Test Compatibility:** `is_flag_enabled(flag_key, *, setting_name=None)` checks `@override_settings(...)` attributes first, evaluates via Flagsmith second, and falls back to `LEGACY_DEFAULTS` if Flagsmith is unconfigured or unreachable.
- **Credential Separation:** `FLAGSMITH_SERVER_SIDE_ENVIRONMENT_KEY` (`ser.*`) is read from environment variables; the CLI's Admin API credential is never written to `settings.py` or committed files.

---

## Architecture & Repository Layout

```text
flagsmith-django-migrator/
├── SKILL.md                          # Spec-compliant Agent Skill (< 250 lines)
├── README.md                         # Setup, Flagsmith usage, and verification guide
├── requirements.txt                  # Python dependencies
├── scripts/
│   ├── scan_django_flags.py          # AST scanner (os.getenv, os.environ.get, FEATURE_FLAGS)
│   ├── validate_plan.py              # CLI context check, prod blocker, create/reuse/conflict
│   ├── provision_flags.py            # Development-only Flagsmith CLI provisioning & eval check
│   ├── apply_migration.py            # Surgical UTF-8 byte-span AST rewriter + SDK helper
│   └── generate_report.py            # Renders MIGRATION_REPORT.md
├── references/
│   ├── supported-patterns.md         # Supported AST patterns & excluded secrets/infra
│   ├── flagsmith-cli.md              # Verified Go CLI v2 commands & --jq filters
│   ├── django-sdk-integration.md     # Python SDK signatures, caching & test overrides
│   └── migration-safety.md           # Production locks, dry-run & targeted rollback rules
├── assets/
│   └── migration-report-template.md  # Report template
├── demo/
│   └── legacy-django-app/            # Runnable Django + pytest demo fixture
└── tests/                            # Unit & safety tests
```

---

## Setup Steps

### 1. Prerequisites
- **Python 3.12+** (tested with Python `3.15.2`) and `uv` (or `venv` + `pip`)
- **Flagsmith Go CLI v2** (`v2.0.0+`):
  - Windows PowerShell: `irm https://raw.githubusercontent.com/Flagsmith/flagsmith-cli/main/install.ps1 | iex`
  - macOS / Linux: `curl -fsSL https://get.flagsmith.com | sh`
- **Git**, **jq**, and **ripgrep (`rg`)**

### 2. Install Python Dependencies
```powershell
cd flagsmith-django-migrator
uv venv --python 3.15.2
uv pip install -r requirements.txt
```

### 3. Configure Flagsmith Cloud
1. Create a free project in [Flagsmith Cloud](https://app.flagsmith.com/) (e.g., `django-migrator-demo`) with `Development` and `Production` environments.
2. Pre-create one feature named `enable_beta_search` and set it to **Enabled** in `Development` (used to demonstrate `reuse` detection).
3. Authenticate the CLI:
   ```powershell
   flagsmith login
   flagsmith auth status --json --jq "{user: .user.email, source: .source}"
   ```

---

## Verification & Demo

### Run Unit & Safety Tests
```powershell
.\.venv\Scripts\pytest.exe tests/ -v
```

### Validate Agent Skill Specification
```powershell
cd ..
.\flagsmith-django-migrator\.venv\Scripts\skills-ref.exe validate .\flagsmith-django-migrator
```

### Run End-to-End Demo on a Clean Copy
Keep `demo/legacy-django-app/` clean in Git by running the migration against a temporary copy:
```powershell
Copy-Item demo\legacy-django-app C:\Temp\demo-migrator-test -Recurse
cd C:\Temp\demo-migrator-test
flagsmith init   # Select your project and Development environment

python D:\path\to\flagsmith-django-migrator\scripts\scan_django_flags.py --root . --output migration_plan.json
python D:\path\to\flagsmith-django-migrator\scripts\validate_plan.py --plan migration_plan.json --output migration_plan.json
python D:\path\to\flagsmith-django-migrator\scripts\provision_flags.py --plan migration_plan.json --apply
python D:\path\to\flagsmith-django-migrator\scripts\apply_migration.py --plan migration_plan.json --root . --apply
python D:\path\to\flagsmith-django-migrator\scripts\generate_report.py --plan migration_plan.json --root . --output MIGRATION_REPORT.md
pytest tests -v
```

---

## Token Efficiency & Safety Highlights
- **Zero-Token Code Edits:** AST scanning and surgical UTF-8 byte-span replacements run deterministically in `scripts/*.py` instead of streaming full Django files through an LLM.
- **Compact CLI Payloads:** Every `flagsmith` read command uses `--json --jq` projections.
- **Progressive Disclosure:** `SKILL.md` is 68 lines; detailed references load from `references/` only when needed.
- **Safety by Default:** Dry-run mode by default, hard block on `prod`/`production`/`live` environments, `[y/N]` approval gates, and per-file backups in `.migrator-backups/` for targeted `--rollback`.
