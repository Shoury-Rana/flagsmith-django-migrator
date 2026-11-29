# Flagsmith Django Migration Report

- **Target Repository:** `{repo_root}`
- **Flagsmith Project:** `{project}`
- **Flagsmith Environment:** `{environment}`
- **Generated At:** `{timestamp}`

## Summary
- **Migrated Flags:** {migrated_count}
- **Reused Existing Flags:** {reused_count}
- **Skipped / Manual Review:** {skipped_count}
- **Conflicts:** {conflict_count}

## Migrated & Provisioned Flags
{migrated_table}

## Skipped / Excluded Candidates
{skipped_table}

## Modified Files
{modified_files}

## Verification Results
{verification_results}

## Remaining Manual Steps
1. Add `FLAGSMITH_SERVER_SIDE_ENVIRONMENT_KEY=<your_dev_server_side_key>` to your gitignored `.env`.
2. Review `git diff` and test in your local Django environment.
3. Promote flags to Production manually via the Flagsmith dashboard when ready.

## Rollback Instructions
- Restore modified files from `.migrator-backups/` or run `git restore <modified_files>`.
- Remove newly provisioned Development flags in Flagsmith if no longer needed.
